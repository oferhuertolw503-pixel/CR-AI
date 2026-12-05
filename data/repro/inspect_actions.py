import pyarrow.parquet as pq, json
p = 'data/raw/il/actions_part-000000.parquet'
f = pq.ParquetFile(p)
print('rows', f.metadata.num_rows, 'cols', f.metadata.num_columns)
print(f.schema_arrow)
t = f.read_row_group(0)
d = t.to_pylist()
print('sample keys', list(d[0].keys()))
for k, v in d[0].items():
    print(' ', k, '=', repr(v)[:160])
# distinct replay_tag count in first row group
import collections
print('rows in rg0', len(d))
