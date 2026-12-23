//! prost's side of cinch-protobuf's bench, as compare.cinch calls it through cinch-bindings'
//! `crates` route (bench/routes.cinch): prost's own `decode` and `encode_to_vec`, and the plain
//! functions a Rust program would write around them, [`example_bytes`], [`answer`],
//! [`byte_len`] and [`byte_sum`].
//!
//! The message is `bench.Order` (bench/bench.proto). Rust's side is the structs below, written
//! as `prost-build` would write them, with prost's derive building the codec; no code generator
//! runs.
// The clocks compare.cinch reads around each call: wall, thread CPU, process CPU, the CPU.
pub mod clocks;

use prost::Message;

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
