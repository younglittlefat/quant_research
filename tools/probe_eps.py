from common.mysql_manager import MySQLManager
from common.research_mysql_profile import apply_research_mysql_profile
apply_research_mysql_profile('local-defaults')
m=MySQLManager(initialize_schema=False)
for table in ['stock_income_statement','small_cap_opt06_income_vip']:
    print(table,[r['Field'] for r in m._fetchall('SHOW COLUMNS FROM '+table)])
print('indicator coverage',m._fetchall('SELECT COUNT(*) n,COUNT(eps) eps,COUNT(dt_eps) dt_eps FROM stock_financial_indicator'))
