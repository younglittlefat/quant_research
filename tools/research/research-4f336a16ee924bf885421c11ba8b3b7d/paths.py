from study import OUT
from quant_research.adapters.storage import RunStore
def campaign_root(item):return OUT/'campaign'/item
def result_path(item):return campaign_root(item)/'bank_fire_cashflow/items'/item/'result.json'
def account_cache(item):return RunStore(campaign_root(item)/'_accounts')
