"""Export dated classifications from the licensed December 2021 SQL snapshot.
The source database is read only. SQL work uses session-local temporary tables.
Passwords come from SQLCMDPASSWORD (host) or MSSQL_SA_PASSWORD (container).
Run --inspect first to verify the supplied field map against the source schema.
"""
from pathlib import Path
import argparse,csv,json,os,re,shlex,shutil,subprocess,sys,tempfile
import pandas as pd
HERE=Path(__file__).resolve().parent
OC=HERE.parent
p=argparse.ArgumentParser(description=__doc__)
p.add_argument('--group',required=True,choices=['belarus_hungary','poland_czechia_romania'])
p.add_argument('--database',required=True)
p.add_argument('--container',help='Optional SQL Server Docker container')
p.add_argument('--server',default='localhost');p.add_argument('--user',default='sa')
p.add_argument('--sqlcmd',default='sqlcmd');p.add_argument('--docker',default='docker')
p.add_argument('--field-map',type=Path,default=HERE/'metadata_fields2021.json')
p.add_argument('--inspect',action='store_true')
a=p.parse_args();raw=OC.parent/'raw_data'/'other_countries'/a.group;logs=OC/'logs'
logs.mkdir(parents=True,exist_ok=True);raw.mkdir(parents=True,exist_ok=True)
def ident(x):
 if not isinstance(x,str) or not x or '\x00' in x:raise ValueError('Invalid SQL identifier')
 return '['+x.replace(']',']]')+']'
def table(x):return '.'.join(ident(v) for v in x.split('.'))
def literal(x):return "N'"+x.replace("'","''")+"'"
base=['-d',a.database,'-S',a.server,'-U',a.user,'-C','-b','-r','1','-W','-h','-1','-w','65535','-s','\t','-t','0','-l','60','-i','/dev/stdin']
if a.container:
 client='/opt/mssql-tools18/bin/sqlcmd' if a.sqlcmd=='sqlcmd' else a.sqlcmd
 shell='export SQLCMDPASSWORD="$MSSQL_SA_PASSWORD"; exec '+shlex.join([client,*base])
 cmd=[a.docker,'exec','-i',a.container,'bash','-lc',shell]
else:cmd=[a.sqlcmd,*base]
def run(sql,target):
 with target.open('w',encoding='utf-8') as out,(logs/f'metadata_sql_{a.group}.log').open('w') as err:
  subprocess.run(cmd,input='SET NOCOUNT ON;\n'+sql,text=True,stdout=out,stderr=err,check=True)
if a.inspect:
 sql="""SELECT s.name,t.name,c.column_id,c.name,ty.name,c.max_length
 FROM sys.tables t JOIN sys.schemas s ON t.schema_id=s.schema_id
 JOIN sys.columns c ON t.object_id=c.object_id JOIN sys.types ty ON ty.user_type_id=c.user_type_id
 WHERE t.name IN ('Industry_classifications','Legal_info','Identifiers','BvD_ID_and_Name')
 ORDER BY t.name,c.column_id;"""
 target=raw/'metadata2021_schema.tsv';run(sql,target);print('Schema saved:',target);sys.exit(0)
f=json.loads(a.field_map.read_text());ind=f['industry'];leg=f['legal']
ids=sorted(set((raw/'potential_company_ids.txt').read_text().splitlines()));assert ids and all(x for x in ids)
# Exact and unique official baseline aliases only. Never match by company name.
wanted=set(ids);aliases={}
changes=pd.read_csv(OC.parent/'raw_data/other_countries/identifier_changes.csv',dtype=str,keep_default_na=False)
possible={}
for x,y in changes[['old_id','new_id']].itertuples(index=False,name=None):
 if x in wanted and x!=y:possible.setdefault(x,set()).add(y)
 if y in wanted and x!=y:possible.setdefault(y,set()).add(x)
aliases={k:next(iter(v))for k,v in possible.items()if len(v)==1}
rows=[(v,v,0) for v in ids]+[(v,aliases[v],1) for v in ids if v in aliases and aliases[v]!=v]
statements=['CREATE TABLE #requested (bvd varchar(128) NOT NULL PRIMARY KEY);','CREATE TABLE #keys (bvd varchar(128) NOT NULL,lookup_id varchar(128) NOT NULL,priority tinyint NOT NULL,PRIMARY KEY(lookup_id,bvd));']
for j in range(0,len(ids),1000):statements.append('INSERT INTO #requested VALUES '+','.join('('+literal(v)+')' for v in ids[j:j+1000])+';')
for j in range(0,len(rows),1000):statements.append('INSERT INTO #keys VALUES '+','.join('('+literal(v)+','+literal(k)+','+str(pr)+')' for v,k,pr in rows[j:j+1000])+';')
def txt(alias,key):
 x=alias+'.'+ident(key)
 return 'NULLIF(LTRIM(RTRIM(REPLACE(REPLACE(REPLACE(CONVERT(nvarchar(255),'+x+'),CHAR(9),\' \'),CHAR(10),\' \'),CHAR(13),\' \'))),\'\')'
nace=txt('s',ind['nace']);sector=txt('s',ind['sector'])
# The map explicitly specifies how the dated source encodes incorporation.
if leg['date_format']=='sql_date':inc='CONVERT(varchar(10),s.'+ident(leg['incorporation'])+',23)'
elif leg['date_format']=='yyyymmdd':inc='CONVERT(varchar(10),TRY_CONVERT(date,'+txt('s',leg['incorporation'])+',112),23)'
elif leg['date_format']=='iso':inc='CONVERT(varchar(10),TRY_CONVERT(date,'+txt('s',leg['incorporation'])+',23),23)'
else:raise ValueError('Verify the incorporation encoding in the field map')
query=f'''
WITH iraw AS (
 SELECT k.bvd,k.lookup_id,k.priority,CASE WHEN s.{ident(ind['id'])} IS NULL THEN 0 ELSE 1 END present,
 {nace} nace,{sector} sector FROM #keys k LEFT JOIN {table(ind['table'])} s ON s.{ident(ind['id'])}=k.lookup_id
), igroup AS (
 SELECT bvd,lookup_id,priority,MAX(present) present,
 CASE WHEN COUNT(DISTINCT nace)<=1 THEN MAX(nace) END nace,
 CASE WHEN COUNT(DISTINCT sector)<=1 THEN MAX(sector) END sector,
 CASE WHEN COUNT(DISTINCT nace)>1 OR COUNT(DISTINCT sector)>1 THEN 1 ELSE 0 END conflict
 FROM iraw GROUP BY bvd,lookup_id,priority
), irank AS (
 SELECT *,ROW_NUMBER() OVER(PARTITION BY bvd ORDER BY present DESC,priority) rn FROM igroup
), lraw AS (
 SELECT k.bvd,k.lookup_id,k.priority,CASE WHEN s.{ident(leg['id'])} IS NULL THEN 0 ELSE 1 END present,
 {inc} incorporation,
 CASE WHEN {txt('s',leg['incorporation'])} IS NOT NULL AND {inc} IS NULL THEN 1 ELSE 0 END invalid_date
 FROM #keys k LEFT JOIN {table(leg['table'])} s ON s.{ident(leg['id'])}=k.lookup_id
), lgroup AS (
 SELECT bvd,lookup_id,priority,MAX(present) present,
 CASE WHEN COUNT(DISTINCT incorporation)<=1 THEN MAX(incorporation) END incorporation,
 MAX(invalid_date) invalid_date,CASE WHEN COUNT(DISTINCT incorporation)>1 THEN 1 ELSE 0 END conflict
 FROM lraw GROUP BY bvd,lookup_id,priority
), lrank AS (
 SELECT *,ROW_NUMBER() OVER(PARTITION BY bvd ORDER BY present DESC,priority) rn FROM lgroup
)
SELECT r.bvd,COALESCE(i.nace,''),COALESCE(i.sector,''),COALESCE(l.incorporation,''),
 CASE WHEN i.present=1 THEN CASE WHEN i.priority=0 THEN 'exact' ELSE 'official_alias' END ELSE '' END,
 CASE WHEN l.present=1 THEN CASE WHEN l.priority=0 THEN 'exact' ELSE 'official_alias' END ELSE '' END,
 i.conflict,l.conflict,l.invalid_date
FROM #requested r LEFT JOIN irank i ON i.bvd=r.bvd AND i.rn=1
LEFT JOIN lrank l ON l.bvd=r.bvd AND l.rn=1 ORDER BY r.bvd;
'''
target=raw/'metadata2021_selected.tsv';run('\n'.join(statements)+query,target)
cols=['bvd','nace','bvd_sector','incorporation','industry_match','legal_match','industry_conflict','legal_conflict','invalid_incorporation']
z=pd.read_csv(target,sep='\t',header=None,names=cols,dtype=str,keep_default_na=False)
assert not z.bvd.duplicated().any() and set(z.bvd)==wanted
for v in cols[6:]:z[v]=pd.to_numeric(z[v]);assert z[v].isin([0,1]).all()
assert z.invalid_incorporation.eq(0).all(),'Unexpected date strings: verify encoding before using the export'
z.to_csv(raw/'company_metadata2021.csv',index=False)
provenance={'release':'SQL Data (as of Dec. 2021)','database':a.database,'field_map':f,'requested_companies':len(z),'industry_matched':int(z.industry_match.ne('').sum()),'legal_matched':int(z.legal_match.ne('').sum()),'industry_conflicts':int(z.industry_conflict.sum()),'legal_conflicts':int(z.legal_conflict.sum())}
(raw/'metadata_complete_manifest.json').write_text(json.dumps(provenance,indent=2))
print(json.dumps(provenance,indent=2))
