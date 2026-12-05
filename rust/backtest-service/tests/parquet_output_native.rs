#[path = "../src/parquet_output.rs"]
mod parquet_output;

use bytes::Bytes;
use parquet::basic::{LogicalType, TimeUnit};
use parquet::file::reader::{FileReader, SerializedFileReader};
use parquet_output::{encode, Column, Values};
use std::path::PathBuf;
use std::process::Command;

fn populated() -> Vec<u8> {
    encode(&[
        Column {
            name: "symbol",
            values: Values::Utf8(&[Some("趋势"), None, Some(""), Some("001")]),
        },
        Column {
            name: "quantity",
            values: Values::Int64(&[
                Some(9_007_199_254_740_993),
                Some(i64::MIN),
                Some(i64::MAX),
                Some(-100),
            ]),
        },
        Column {
            name: "amount",
            values: Values::Double(&[Some(-0.0), Some(0.0), Some(1.000_000_000_000_000_2), None]),
        },
        Column {
            name: "filled",
            values: Values::Bool(&[Some(true), None, Some(false), Some(true)]),
        },
        Column {
            name: "posted_at",
            values: Values::TimestampNs(&[
                None,
                Some(-1),
                Some(1),
                Some(1_577_923_200_000_000_042),
            ]),
        },
        Column {
            name: "unused",
            values: Values::Null(4),
        },
    ])
    .unwrap()
}

fn empty() -> Vec<u8> {
    encode(&[
        Column {
            name: "symbol",
            values: Values::Null(0),
        },
        Column {
            name: "amount",
            values: Values::Null(0),
        },
        Column {
            name: "quantity",
            values: Values::Int64(&[]),
        },
    ])
    .unwrap()
}

#[test]
fn writes_populated_and_empty_parquet_schemas() {
    let reader = SerializedFileReader::new(Bytes::from(populated())).unwrap();
    let file = reader.metadata().file_metadata();
    assert_eq!(file.num_rows(), 4);
    let schema = file.schema_descr();
    assert_eq!(schema.column(0).logical_type(), Some(LogicalType::String));
    assert!(matches!(
        schema.column(4).logical_type(),
        Some(LogicalType::Timestamp {
            is_adjusted_to_u_t_c: false,
            unit: TimeUnit::NANOS(_),
        })
    ));
    assert_eq!(schema.column(5).logical_type(), Some(LogicalType::Unknown));

    let reader = SerializedFileReader::new(Bytes::from(empty())).unwrap();
    let file = reader.metadata().file_metadata();
    assert_eq!(file.num_rows(), 0);
    assert_eq!(
        file.schema_descr().column(0).logical_type(),
        Some(LogicalType::Unknown)
    );
    assert_eq!(file.schema_descr().column(2).name(), "quantity");
}

#[test]
fn rejects_duplicate_names_and_mismatched_column_lengths() {
    let column = |name, len| Column {
        name,
        values: Values::Null(len),
    };
    assert!(encode(&[column("symbol", 0), column("symbol", 0)]).is_err());
    assert!(encode(&[column("symbol", 0), column("quantity", 1)]).is_err());
}

#[test]
#[ignore = "requires QR_PARQUET_PYTHON with PyArrow and pandas, and an isolated QR_PARQUET_FIXTURE_DIR"]
fn matches_pandas_no_index_output() {
    let directory = PathBuf::from(std::env::var_os("QR_PARQUET_FIXTURE_DIR").unwrap());
    let filled_path = directory.join("populated.parquet");
    let empty_path = directory.join("empty.parquet");
    std::fs::write(&filled_path, populated()).unwrap();
    std::fs::write(&empty_path, empty()).unwrap();
    let result = Command::new(std::env::var_os("QR_PARQUET_PYTHON").unwrap())
        .args(["-c", PYTHON_CHECK])
        .args([filled_path, empty_path])
        .output()
        .unwrap();
    assert!(
        result.status.success(),
        "{}",
        String::from_utf8_lossy(&result.stderr)
    );
    println!("{}", String::from_utf8_lossy(&result.stdout));
}

const PYTHON_CHECK: &str = r#"
from io import BytesIO
import json
import sys

import numpy as np
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

filled = pd.DataFrame({
    'symbol': ['\u8d8b\u52bf', None, '', '001'],
    'quantity': [9007199254740993, -(2**63), 2**63-1, -100],
    'amount': [-0.0, 0.0, 1.0000000000000002, None],
    'filled': [True, None, False, True],
    'posted_at': [pd.NaT, pd.Timestamp(-1), pd.Timestamp(1), pd.Timestamp(1577923200000000042)],
    'unused': [None] * 4,
}, index=pd.Index([70, 74, 71, 73], name='omitted_index'))
empty = pd.DataFrame({'symbol': pd.Series(dtype='object'), 'amount': pd.Series(dtype='object'),
                      'quantity': pd.Series(dtype='int64')})

for path, expected in zip(sys.argv[1:], [filled, empty], strict=True):
    original = expected.to_parquet(index=False)
    original_arrow = pq.read_table(BytesIO(original))
    actual_arrow = pq.read_table(path)
    assert actual_arrow.schema.equals(original_arrow.schema, check_metadata=False), actual_arrow.schema
    assert actual_arrow.equals(original_arrow), actual_arrow
    assert 'omitted_index' not in actual_arrow.schema.names
    metadata = json.loads(actual_arrow.schema.metadata[b'pandas'])
    original_metadata = json.loads(original_arrow.schema.metadata[b'pandas'])
    for key in ('index_columns', 'column_indexes', 'columns', 'attributes'):
        assert metadata[key] == original_metadata[key], (key, metadata[key], original_metadata[key])
    assert metadata['creator']['library'] == 'qr-backtest'
    actual = pd.read_parquet(path)
    reference = pd.read_parquet(BytesIO(original))
    pd.testing.assert_frame_equal(actual, reference, check_exact=True, check_index_type=True)
    assert isinstance(actual.index, pd.RangeIndex) and actual.index.name is None
    if len(actual):
        np.testing.assert_array_equal(actual['amount'].to_numpy()[:3].view(np.uint64),
                                      reference['amount'].to_numpy()[:3].view(np.uint64))

print(f'PyArrow {pa.__version__} and pandas {pd.__version__}: schemas, NULLs, values and RangeIndex match')
"#;
