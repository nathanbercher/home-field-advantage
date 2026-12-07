import io, zipfile
import pandas as pd

GAZ = 'data_raw/2025_Gaz_counties_national_2026-10-22.zip'
ZORI = 'data_raw/zillow_zori_county_2026-11-03.csv'
OUT = 'output/join_warmup.xlsx'

z = zipfile.ZipFile(GAZ)
g = pd.read_csv(io.BytesIO(z.read(z.namelist()[0])), sep='|', dtype=str, encoding='latin-1')
g.columns = g.columns.str.strip()
counties = g.loc[g['USPS'] == 'AR', ['GEOID', 'NAME', 'ALAND_SQMI']].copy()
counties['ALAND_SQMI'] = counties['ALAND_SQMI'].astype(float)

r = pd.read_csv(ZORI, dtype=str)
last = r.columns[-1]
rents = r.loc[r['State'] == 'AR', ['RegionName', 'StateCodeFIPS', 'MunicipalCodeFIPS', last]].copy()
rents[last] = rents[last].astype(float)

with pd.ExcelWriter(OUT, engine='openpyxl') as w:
    counties.to_excel(w, sheet_name='counties', index=False)
    rents.to_excel(w, sheet_name='rents', index=False)
print('last month column:', last)
print('counties', counties.shape, 'rents', rents.shape)
