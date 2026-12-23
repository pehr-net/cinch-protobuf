//! prost's side of cinch-protobuf's bench, and the hand-written C-ABI shims the routes are
//! measured against.
//!
//! compare.cinch calls prost through cinch-bindings' `crates` route (bench/routes.cinch):
//! prost's own `decode` and `encode_to_vec`, and the plain functions a Rust program would write
//! around them, [`example_bytes`], [`answer`], [`byte_len`] and [`byte_sum`]. The C functions
//! below run the same workloads behind a C ABI, prost and Google's Python runtime on upb through
//! CPython embedded in the caller's process: a second way to the same libraries.
//!
//! The message is `bench.Order` (bench/bench.proto). Rust's side is the structs below, written
//! as `prost-build` would write them, with prost's derive building the codec; no code generator
//! runs. Python's side builds its classes at run time from the descriptor set protoc writes
//! from the same file, as Cinch does.
//!
//! Each workload is one C function with one contract, kept by compare.cinch's own side too:
//!
//! - [`cmp_bench_input`]: the example order, encoded by prost, written into the caller's
//!   buffer; every library reads these bytes.
//! - [`cmp_prost_read`]: `passes` decodes of the caller's bytes, each followed by reading the
//!   order's answer ([`answer`]), summed.
//! - [`cmp_prost_write`]: the bytes decoded once, then encoded `count` times, summing the
//!   lengths, then every byte of the last encoding added, so the sum depends on the bytes.
//!
//! [`cmp_upb_read`] and [`cmp_upb_write`] keep the same contracts in Python ([`PYTHON`]);
//! [`cmp_python_start`] starts the interpreter, imports the runtime and builds the class, so a
//! caller can leave that out of what it times. The crate is built with `panic = "abort"`, so
//! nothing unwinds into the caller.
use std::sync::OnceLock;

use prost::Message;
use pyo3::prelude::*;
use pyo3::types::{PyBytes, PyModule};

#[derive(Clone, PartialEq, prost::Message)]
pub struct Address {
    #[prost(string, tag = "1")]
    pub street: String,
    #[prost(string, tag = "2")]
    pub city: String,
    #[prost(string, tag = "3")]
    pub zip: String,
}

#[derive(Clone, PartialEq, prost::Message)]
pub struct Item {
    #[prost(string, tag = "1")]
    pub sku: String,
    #[prost(int32, tag = "2")]
    pub quantity: i32,
    #[prost(int64, tag = "3")]
    pub price_micros: i64,
    #[prost(string, repeated, tag = "4")]
    pub tags: Vec<String>,
}

#[derive(Clone, PartialEq, prost::Message)]
pub struct Order {
    #[prost(uint64, tag = "1")]
    pub id: u64,
    #[prost(string, tag = "2")]
    pub customer: String,
    #[prost(message, repeated, tag = "3")]
    pub items: Vec<Item>,
    #[prost(int32, repeated, tag = "4")]
    pub codes: Vec<i32>,
    #[prost(double, tag = "5")]
    pub total: f64,
    #[prost(bool, tag = "6")]
    pub paid: bool,
    #[prost(message, optional, tag = "7")]
    pub ship_to: Option<Address>,
}

/// What a workload returns when its library fails.
const FAILED: i64 = i64::MIN;

/// The example order: 64 items of three tags each (one not ASCII), 128 codes, a third of them
/// negative.
pub fn example_order() -> Order {
    let tags = ["red", "large", "café"];
    Order {
        id: 1_234_567_890_123,
        customer: "Ada Lovelace & Co.".to_string(),
        items: (0..64i64)
            .map(|i| Item {
                sku: format!("SKU-{:05}", (i * 7919) % 100_000),
                quantity: ((i * 37) % 11 + 1) as i32,
                price_micros: 1_000_000 + i * 12_345,
                tags: (0..3).map(|t| tags[((i + t) % 3) as usize].to_string()).collect(),
            })
            .collect(),
        codes: (0..128i64).map(|i| (((i * 2_654_435_761) % (1 << 31)) - (1 << 30)) as i32).collect(),
        total: 12_345.678,
        paid: true,
        ship_to: Some(Address {
            street: "1 Analytical Engine Way".to_string(),
            city: "London".to_string(),
            zip: "N1 9GU".to_string(),
        }),
    }
}

/// What a read of the order sums: the id, the customer's length in bytes, every item's quantity
/// and tag count, the codes' count and sum, the paid flag and the city's length in bytes.
pub fn answer(o: &Order) -> i64 {
    let mut acc = o.id as i64 + o.customer.len() as i64;
    for it in &o.items {
        acc = acc.wrapping_add(it.quantity as i64 + it.tags.len() as i64);
    }
    acc = acc.wrapping_add(o.codes.len() as i64);
    for c in &o.codes {
        acc = acc.wrapping_add(*c as i64);
    }
    acc + o.paid as i64 + o.ship_to.as_ref().map_or(0, |a| a.city.len() as i64)
}

/// The example order, encoded by prost: the bytes every library reads.
pub fn example_bytes() -> Vec<u8> {
    example_order().encode_to_vec()
}

/// The length of an encoding, as a Rust program reads it from the `Vec` prost returns.
pub fn byte_len(b: &[u8]) -> i64 {
    b.len() as i64
}

/// Every byte of an encoding added up, so a sum depends on the bytes written.
pub fn byte_sum(b: &[u8]) -> i64 {
    b.iter().fold(0i64, |a, x| a.wrapping_add(*x as i64))
}

unsafe fn input<'a>(p: *const u8, len: i64) -> &'a [u8] {
    unsafe { std::slice::from_raw_parts(p, len as usize) }
}

/// Write the example order's bytes into `out` (room for `cap`); their length, or [`FAILED`]
/// when they do not fit.
#[unsafe(no_mangle)]
pub extern "C" fn cmp_bench_input(out: *mut u8, cap: i64) -> i64 {
    let bytes = example_order().encode_to_vec();
    if bytes.len() as i64 > cap {
        return FAILED;
    }
    unsafe { std::ptr::copy_nonoverlapping(bytes.as_ptr(), out, bytes.len()) };
    bytes.len() as i64
}

#[unsafe(no_mangle)]
pub extern "C" fn cmp_prost_read(p: *const u8, len: i64, passes: i64) -> i64 {
    let b = unsafe { input(p, len) };
    let mut acc = 0i64;
    for _ in 0..passes {
        match Order::decode(std::hint::black_box(b)) {
            Ok(o) => acc = acc.wrapping_add(answer(&o)),
            Err(_) => return FAILED,
        }
    }
    acc
}

#[unsafe(no_mangle)]
pub extern "C" fn cmp_prost_write(p: *const u8, len: i64, count: i64) -> i64 {
    let Ok(o) = Order::decode(unsafe { input(p, len) }) else { return FAILED };
    let mut acc = 0i64;
    let mut last = Vec::new();
    for _ in 0..count {
        last = std::hint::black_box(&o).encode_to_vec();
        acc = acc.wrapping_add(last.len() as i64);
    }
    last.iter().fold(acc, |a, x| a.wrapping_add(*x as i64))
}

/// The Python side: the workloads as a user of the Python runtime writes them, with the
/// message class built from the descriptor set at run time.
const PYTHON: &std::ffi::CStr = cr#"
from google.protobuf import descriptor_pb2, descriptor_pool, message_factory
from google.protobuf.internal import api_implementation

Order = None

def start(path):
    global Order
    with open(path, 'rb') as f:
        fds = descriptor_pb2.FileDescriptorSet.FromString(f.read())
    pool = descriptor_pool.DescriptorPool()
    for fd in fds.file:
        pool.Add(fd)
    Order = message_factory.GetMessageClass(pool.FindMessageTypeByName('bench.Order'))
    return 0 if api_implementation.Type() == 'upb' else 1

def answer(o):
    acc = o.id + len(o.customer.encode()) + len(o.codes) + sum(o.codes)
    for it in o.items:
        acc += it.quantity + len(it.tags)
    return acc + (1 if o.paid else 0) + len(o.ship_to.city.encode())

def read(b, passes):
    acc = 0
    for _ in range(passes):
        acc += answer(Order.FromString(b))
    return acc

def write(b, count):
    o = Order.FromString(b)
    acc = 0
    last = b''
    for _ in range(count):
        last = o.SerializeToString()
        acc += len(last)
    return acc + sum(last)
"#;

static PYTHON_MODULE: OnceLock<Option<Py<PyModule>>> = OnceLock::new();

fn python_module(py: Python<'_>) -> Option<&'static Py<PyModule>> {
    PYTHON_MODULE
        .get_or_init(|| PyModule::from_code(py, PYTHON, c"cinch_protobuf_python.py", c"cinch_protobuf_python").ok().map(Bound::unbind))
        .as_ref()
}

/// Python's answer to `module.function(*args)`, wrapped to 64 bits as the contract's sums are.
fn python_answer(r: PyResult<Bound<'_, PyAny>>) -> Option<i64> {
    r.ok()?.extract::<i128>().ok().map(|v| v as i64)
}

/// Start CPython, put the directory `CINCH_PROTOBUF_SITE` names (the venv's site-packages,
/// where the runtime is installed) on its path, import the runtime and build the class from
/// the descriptor set at `path`. 0; 1 when the runtime is not the upb one; [`FAILED`] when it
/// cannot be imported.
#[unsafe(no_mangle)]
pub extern "C" fn cmp_python_start(path: *const u8, len: i64) -> i64 {
    let path = String::from_utf8_lossy(unsafe { input(path, len) }).into_owned();
    Python::attach(|py| {
        if let Ok(site) = std::env::var("CINCH_PROTOBUF_SITE") {
            let sys = py.import("sys").ok()?;
            sys.getattr("path").ok()?.call_method1("insert", (0, site)).ok()?;
        }
        let f = python_module(py)?.bind(py).getattr("start").ok()?;
        python_answer(f.call1((path,)))
    })
    .unwrap_or(FAILED)
}

fn python_call(name: &str, p: *const u8, len: i64, n: i64) -> i64 {
    let b = unsafe { input(p, len) };
    Python::attach(|py| {
        let f = python_module(py)?.bind(py).getattr(name).ok()?;
        python_answer(f.call1((PyBytes::new(py, b), n)))
    })
    .unwrap_or(FAILED)
}

#[unsafe(no_mangle)]
pub extern "C" fn cmp_upb_read(p: *const u8, len: i64, passes: i64) -> i64 {
    python_call("read", p, len, passes)
}

#[unsafe(no_mangle)]
pub extern "C" fn cmp_upb_write(p: *const u8, len: i64, count: i64) -> i64 {
    python_call("write", p, len, count)
}
