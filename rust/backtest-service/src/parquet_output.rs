//! Flat, typed ledger encoding shared by the native account implementations.
use parquet::basic::{Compression, LogicalType, Repetition, TimeUnit, Type as PhysicalType};
use parquet::data_type::{
    BoolType, ByteArray, ByteArrayType, DataType, DoubleType, Int32Type, Int64Type,
};
use parquet::errors::{ParquetError, Result};
use parquet::file::properties::WriterProperties;
use parquet::file::writer::{SerializedColumnWriter, SerializedFileWriter};
use parquet::format::{KeyValue, NanoSeconds};
use parquet::schema::types::Type;
use serde_json::json;
use std::collections::BTreeSet;
use std::sync::Arc;

pub struct Column<'a> {
    pub name: &'a str,
    pub values: Values<'a>,
}

pub enum Values<'a> {
    Utf8(&'a [Option<&'a str>]),
    /// Pandas StringDtype, stored as Arrow UTF-8 with its original pandas dtype.
    PandasString(&'a [Option<&'a str>]),
    Int64(&'a [Option<i64>]),
    Double(&'a [Option<f64>]),
    Bool(&'a [Option<bool>]),
    /// Time-zone-naive nanoseconds since the Unix epoch.
    TimestampNs(&'a [Option<i64>]),
    /// An Arrow null column, including zero-row columns with no inferred type.
    Null(usize),
}

impl Values<'_> {
    fn len(&self) -> usize {
        match self {
            Self::Utf8(values) | Self::PandasString(values) => values.len(),
            Self::Int64(values) | Self::TimestampNs(values) => values.len(),
            Self::Double(values) => values.len(),
            Self::Bool(values) => values.len(),
            Self::Null(len) => *len,
        }
    }

    fn schema(
        &self,
    ) -> (
        PhysicalType,
        Option<LogicalType>,
        &'static str,
        &'static str,
    ) {
        match self {
            Self::Utf8(_) => (
                PhysicalType::BYTE_ARRAY,
                Some(LogicalType::String),
                "unicode",
                "object",
            ),
            Self::PandasString(_) => (
                PhysicalType::BYTE_ARRAY,
                Some(LogicalType::String),
                "unicode",
                "string",
            ),
            Self::Int64(_) => (PhysicalType::INT64, None, "int64", "int64"),
            Self::Double(_) => (PhysicalType::DOUBLE, None, "float64", "float64"),
            Self::Bool(values) => {
                let numpy_type = if values.iter().any(Option::is_none) {
                    "object"
                } else {
                    "bool"
                };
                (PhysicalType::BOOLEAN, None, "bool", numpy_type)
            }
            Self::TimestampNs(_) => (
                PhysicalType::INT64,
                Some(LogicalType::Timestamp {
                    is_adjusted_to_u_t_c: false,
                    unit: TimeUnit::NANOS(NanoSeconds {}),
                }),
                "datetime",
                "datetime64[ns]",
            ),
            Self::Null(_) => (
                PhysicalType::INT32,
                Some(LogicalType::Unknown),
                "empty",
                "object",
            ),
        }
    }

    fn write(&self, writer: &mut SerializedColumnWriter<'_>) -> Result<()> {
        match self {
            Self::Utf8(values) | Self::PandasString(values) => {
                write_nullable::<ByteArrayType, _>(writer, values, |value| ByteArray::from(value))
            }
            Self::Int64(values) | Self::TimestampNs(values) => {
                write_nullable::<Int64Type, _>(writer, values, |value| value)
            }
            Self::Double(values) => write_nullable::<DoubleType, _>(writer, values, |value| value),
            Self::Bool(values) => write_nullable::<BoolType, _>(writer, values, |value| value),
            Self::Null(len) => {
                writer
                    .typed::<Int32Type>()
                    .write_batch(&[], Some(&vec![0; *len]), None)?;
                Ok(())
            }
        }
    }
}

fn write_nullable<T: DataType, V: Copy>(
    writer: &mut SerializedColumnWriter<'_>,
    values: &[Option<V>],
    convert: impl Fn(V) -> T::T,
) -> Result<()> {
    let levels: Vec<i16> = values
        .iter()
        .map(|value| i16::from(value.is_some()))
        .collect();
    let present: Vec<_> = values.iter().flatten().copied().map(convert).collect();
    writer
        .typed::<T>()
        .write_batch(&present, Some(&levels), None)?;
    Ok(())
}

/// Encode columns in caller-supplied order. All fields are optional, as in
/// `DataFrame.to_parquet(index=False)`. The caller owns the ledger schema and
/// selects the appropriate type even for empty or all-null columns.
pub fn encode(columns: &[Column<'_>]) -> Result<Vec<u8>> {
    let row_count = columns.first().map_or(0, |column| column.values.len());
    let mut names = BTreeSet::new();
    let mut fields = Vec::with_capacity(columns.len());
    let mut pandas_columns = Vec::with_capacity(columns.len());
    for column in columns {
        if !names.insert(column.name) || column.values.len() != row_count {
            return Err(ParquetError::General(format!(
                "duplicate name or inconsistent row count for Parquet column {:?}",
                column.name
            )));
        }
        let (physical, logical, pandas_type, numpy_type) = column.values.schema();
        let field = Type::primitive_type_builder(column.name, physical)
            .with_repetition(Repetition::OPTIONAL)
            .with_logical_type(logical)
            .build()?;
        fields.push(Arc::new(field));
        pandas_columns.push(json!({
            "name": column.name,
            "field_name": column.name,
            "pandas_type": pandas_type,
            "numpy_type": numpy_type,
            "metadata": null,
        }));
    }
    let schema = Type::group_type_builder("schema")
        .with_fields(fields)
        .build()?;
    let pandas = json!({
        "index_columns": [],
        "column_indexes": [],
        "columns": pandas_columns,
        "attributes": {},
        "creator": {"library": env!("CARGO_PKG_NAME"), "version": env!("CARGO_PKG_VERSION")},
    });
    let properties = WriterProperties::builder()
        .set_compression(Compression::SNAPPY)
        .set_key_value_metadata(Some(vec![KeyValue::new(
            "pandas".to_owned(),
            pandas.to_string(),
        )]))
        .build();
    let mut writer = SerializedFileWriter::new(Vec::new(), Arc::new(schema), Arc::new(properties))?;
    if row_count > 0 {
        let mut group = writer.next_row_group()?;
        for column in columns {
            let mut output = group.next_column()?.ok_or_else(|| {
                ParquetError::General(format!("missing Parquet column {:?}", column.name))
            })?;
            column.values.write(&mut output)?;
            output.close()?;
        }
        group.close()?;
    }
    writer.into_inner()
}
