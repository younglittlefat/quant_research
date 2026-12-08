"""Run paired frozen dividend formations through an isolated compiled Rust order service."""
from contextlib import contextmanager
from hashlib import sha256
from pathlib import Path
import shutil
import socket
import subprocess
from tempfile import TemporaryDirectory

import numpy as np
from ops.backtest_service.form_stock_orders import project
from ops.backtest_service.admit_research_orders import publish_spec, store_for
from ops.backtest_service.service_client import ServiceClient
from quant_research_backtest_service import dividend_first_round as mixed
from quant_research_backtest_service.daily import daily_release, client_token_path
from quant_research_signal_runtime.dividend_research import load_packet, role_market
from spiral_full_reaudit import DEST, LANE, DividendBatch, archive_root, daily, metrics, parquet, read, write

TASK = 'engineering-spiral-clock-20261208'
ROLES = {'d': ['DSD01', 'control_DSD01', 'DSD02'], 'v': ['DSV03'], 'z': ['DSZ04']}
HIDDEN = subprocess.CREATE_NO_WINDOW


@contextmanager
def isolated_service(binary, tmp):
    release = tmp / 'service'
    release.mkdir()
    exe = release / 'qr-backtest.exe'
    shutil.copyfile(binary, exe)
    config = release / 'config.json'
    system = daily_release()
    archive = archive_root() / 'quant_research/tests/spiral-clock-20261208'
    work = archive / 'runs'
    work.mkdir(parents=True, exist_ok=True)
    st = archive.stat()
    identity = dict(volume_serial=st.st_dev, file_index=st.st_ino)
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        port = sock.getsockname()[1]
    prefix = 'qr_bt_eng_rust_spiral_clock_'
    (release/'plans').mkdir()
    write(config, {**read(system/'config.json'), 'plans':[], 'plan_dir':str(release/'plans'), 'store_prefix':prefix})
    install = dict(schema=1, environment='engineering', build_sha256=sha256(exe.read_bytes()).hexdigest(),
                   store_prefix=prefix, archive_root=str(archive), work_root=str(work), port=port,
                   client_token_file=str(client_token_path(read(system/'installation.json'))),
                   rust_engineering_root_identity=identity, receipt_schema='qr-backtest-result-v2')
    write(release/'installation.json',install)
    subprocess.run([exe,'initialize',config], check=True, creationflags=HIDDEN)
    server = subprocess.Popen([exe,'serve',config,str(port)],creationflags=HIDDEN)
    try:
        with ServiceClient(release) as client:
            yield client, exe, config
    finally:
        server.terminate()
        server.wait()


def run(binary):
    import pandas as pd
    pairs = {}
    with TemporaryDirectory(prefix='qr-spiral-clock-') as tmpname:
        tmp = Path(tmpname)
        with isolated_service(binary,tmp) as (client,exe,config):
            for slug, roles in ROLES.items():
                batch = DividendBatch(slug)
                sources = {k:batch.execution[k] for k in ('input_zip_sha256','packet_sha256')}
                with mixed.inputs(batch.store,sources,approved=tuple(sources.values())) as root:
                    full = load_packet(root)['market']
                for clock in ('legacy_v1','pre_open_v2'):
                    folder = tmp/(slug+'-'+clock)
                    folder.mkdir()
                    formation = folder/'formation.parquet'
                    batch.formation.to_parquet(formation,index=False)
                    def ref(p):
                        raw = p.read_bytes()
                        return dict(sha256=sha256(raw).hexdigest(),bytes=len(raw))
                    entries = []
                    controls = ['control_'+r for r in roles if not r.startswith('control_')]
                    for i,role in enumerate(dict.fromkeys([*roles,'base',*controls])):
                        targets = batch.formation.loc[batch.formation.role.eq(role)]
                        market = role_market(full.with_opening_clock(clock),set(targets.ts_code))
                        account = project(market,targets,start='2020-01-01',end='2026-11-30',capital=1000000,
                                          cost=1.,delay=1,policy='core_cash' if role=='base' else 'formation',dividend=True)
                        p = folder/f'projected-{i:03}.json'
                        write(p,account)
                        entries.append(dict(row=dict(role=role,cohort='continuous',scenario='normal'),input_ref=ref(p)))
                    source = dict(trial_id=TASK+'-'+slug+'-'+clock,task_id=TASK,lane=LANE,runner='dividend_search',
                                  accounts=[e['row'] for e in entries])
                    p = folder/'projection.json'
                    contract = {**batch.execution, 'opening_clock':clock}
                    write(p,dict(schema='qr-stock-order-formation-input-v1',source=source,accounts=entries,
                                 details=dict(source_contract=contract,members={formation.name:ref(formation)})))
                    formed = folder/'formed'
                    subprocess.run([exe,'form-stock-orders',p,ref(p)['sha256'],formed],check=True,creationflags=HIDDEN)
                    market_file = folder/'market.json'
                    write(market_file,sources)
                    store = store_for(client.settings)
                    spec = read(formed/'spec.json')
                    files = [market_file, formed/'formation.json', formed/'formation.parquet',
                             *(formed/r['input_file'] for r in spec['accounts']),
                             *(batch.store.resolve(contract[k]['sha256']) for k in ('definition_ref','freeze_ref'))]
                    store.register_objects([store.stage_object(f) for f in files])
                    admission = dict(schema='qr-research-order-admission-v2', formation_contract='dividend_search',
                        trial_id=source['trial_id'], task_id=TASK,lane=LANE,principal='research',
                        build_sha256=client.settings['build_sha256'],strategy_ref=contract['definition_ref'],
                        market_ref=ref(market_file),formation_ref=ref(formed/'formation.json'),source_execution=contract,
                        accounts=read(formed/'bindings.json'),clock=dict(information_cutoff='2026-11-30',
                        execution_phase='open', timezone='Asia/Shanghai'))
                    path = publish_spec(exe.parent,formed,admission,spec['accounts'])
                    plan = client.prepare_orders(path)
                    job = client.submit(plan)
                    if job['state'] != 'succeeded':
                        subprocess.run([exe,'worker-once',config,exe.parent],check=True,creationflags=HIDDEN)
                    client.poll_until_done(job['run_id'],timeout=20)
                    receipt = client.verify(job['run_id'],plan['trial_id'],plan['definition_sha256'],tables=True)
                    for acc in receipt['accounts']:
                        role = acc['role']
                        if role not in roles and (slug,role)!=('d','base'):
                            continue
                        tables = {r['name']:r for r in acc['tables']}
                        def table(name):
                            r = tables[name+'.parquet']
                            return parquet(Path(r['path']),r['sha256'],r['bytes'])
                        equity = table('daily_equity')
                        orders = table('orders')
                        actions = table('corporate_actions')
                        m = metrics(daily(equity))
                        paid = actions[actions.phase.isin(['pay_close','weekend_pay_open'])]
                        tax = table('tax_ledger')
                        collected = float(tax.loc[tax.collection_date.notna(),'tax_cny'].sum())
                        m.update(calendar_cagr=(1+m['total_return'])**(365.25/(pd.Timestamp(equity.trade_date.iloc[-1])
                                     -pd.Timestamp(equity.trade_date.iloc[0])).days)-1,
                                 gross_cash=float(paid.cash.sum()),net_cash=float(paid.cash.sum())-collected,orders=len(orders),
                                 fills=int(orders.fill_quantity.ne(0).sum()))
                        if clock=='legacy_v1':
                            original = batch.scores[role,'normal']['metrics']
                            for k in ('total_return','max_drawdown','sharpe','gross_cash','net_cash'):
                                np.testing.assert_allclose(m[k],original[k],rtol=1e-9,atol=1e-8)
                            old_orders = batch.table(role,'orders')
                            assert (m['orders'],m['fills']) == (len(old_orders),old_orders.fill_quantity.ne(0).sum())
                        name='base_510880' if role=='base' else role
                        pairs.setdefault(name,{})[clock] = dict(metrics=m,run_id=receipt['run_id'],
                            definition_sha256=plan['definition_sha256'],build_sha256=receipt['build_sha256'],
                            archive_sha256=receipt['artifact']['sha256'],verified_accounts=receipt['verified_accounts'],
                            inputs=sources,original=batch.provenance(),hard_lookahead_status=(
                                'no_sw2021_taxonomy' if role=='base' else 'contaminated_sw2021_taxonomy'))
                    print(slug, clock, receipt['run_id'],flush=True)
    for row in pairs.values():
        row['delta'] = {k:v-row['legacy_v1']['metrics'][k] for k,v in row['pre_open_v2']['metrics'].items()}
    write(DEST/'paired-clock.json',pairs)


if __name__=='__main__':
    import sys
    run(Path(sys.argv[1]))

