"""Adapt run-specific closeout to six full bundles, original 04 partial, and 06 zero-account prescreen."""
from pathlib import Path
P=Path.cwd()/ 'tools/research/research-d3d9395c5cd140eb8cfba68941b49a0e/finalize.py'
s=P.read_text(encoding='utf-8')
def sub(old,new):
    global s
    assert old in s, old[:100]
    s=s.replace(old,new,1)
sub("ITEMS=tuple('AER243-%02d'%i for i in range(1,6))", "ITEMS=('AER243-01','AER243-02','AER243-03','AER243-04-R1','AER243-05','AER243-07')\nPARTIAL='AER243-04'\nPRESCREEN='AER243-06'")
sub("""        progress=session.task_progress(ledger)
        assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,5,5,True)
        write_json(REPORT/'acceptance-progress.json',progress)
        write_json(REPORT/'receipts'/'account-readback.json',{
            'run_id':RUN,'formal_comparisons':rows,'formal_role_paths':45,
            'formal_unique_account_ids':len({x['account_id'] for r in rows for x in r['accounts']}),
            'all_unique_account_ids':len(identities),
            'scope':'Five formal nine-role native bundles restored to independent paths; every bundle member SHA and 609-session account manifest/audit rechecked.'})
    print(json.dumps({'N':5,'M':5,'R':5,'formal_role_paths':45,
        'unique_ids':len(identities)},ensure_ascii=False))
""", """        # Original 04 stopped on matched:normal participation after seven native books.
        # Its immutable account files are archived as a separate partial bundle.
        partial_source=ART/'candidates'/PARTIAL/'evaluation'
        partial_summary=read_json(REPORT/'candidates'/PARTIAL/'partial-native-summary.json')
        assert partial_summary['partial_native_paths']==7 and len(partial_summary['rows'])==7
        for entry in partial_summary['rows']:
            assert file_hash(Path(entry['manifest_ref']['path']))==entry['manifest_ref']['sha256']
        partial_bundle=ledger.store.freeze_tree(partial_source)
        partial_destination=ART/'independent-readback'/'AER243-04-original-partial'
        partial_restore=ledger.store.restore_tree(partial_bundle['sha256'],partial_destination)
        partial_members=read_json(ledger.store.resolve(partial_bundle['sha256']))['files']
        assert all(file_hash(partial_destination/name)==row['sha256'] for name,row in partial_members.items())
        partial_store=RunStore(partial_destination/'run')
        partial_ids=set();partial_checked=[]
        for entry in partial_summary['rows']:
            account_id=entry['account_id']
            tables,manifest=partial_store.load_account(account_id,required=True)
            assert len(tables['daily_equity'])==609
            path=partial_destination/'run/accounts'/account_id/'manifest.json'
            assert file_hash(path)==entry['manifest_ref']['sha256']
            partial_ids.add(account_id)
            partial_checked.append({'role':entry['role'],'account_id':account_id,
                                    'manifest_sha256':file_hash(path),'sessions':609})
        prescreen=read_json(ART/'candidates'/PRESCREEN/'prescreen-failure.json')
        assert prescreen['native_accounts']==0 and not prescreen['registered']
        progress=session.task_progress(ledger)
        assert (progress['N'],progress['M'],progress['R'],progress['ready'])==(5,6,6,True)
        write_json(REPORT/'acceptance-progress.json',progress)
        write_json(REPORT/'receipts'/'account-readback.json',{
            'run_id':RUN,'formal_comparisons':rows,'formal_role_paths':54,
            'formal_unique_account_ids':len(identities),
            'original_04_partial':{'bundle':partial_bundle,'restore':partial_restore,
                 'files_verified':len(partial_members),'accounts':partial_checked},
            'original_04_partial_paths':7,
            'prescreen_06':prescreen,
            'all_native_unique_account_ids':len(identities|partial_ids),
            'scope':'Six complete nine-role bundles and original 04 seven-path partial independently restored; every file SHA, account manifest and 609-session equity rechecked. 06 failed pre-account lot screening.'})
    print(json.dumps({'N':5,'M':6,'R':6,'formal_role_paths':54,
        'partial_paths':7,'formal_unique_ids':len(identities),
        'all_native_unique_ids':len(identities|partial_ids)},ensure_ascii=False))
""")
sub("for item in ITEMS:\n        paths += [p for p in (ART/'candidates'/item).iterdir() if p.is_file()]", "for item in (*ITEMS,PARTIAL,PRESCREEN):\n        paths += [p for p in (ART/'candidates'/item).iterdir() if p.is_file()]")
sub("""        for item in ITEMS:
            folder=ART/'candidates'/item
            collect(read_json(folder/'registered-plan.json'))
            collect(read_json(folder/'providers-final.json'))

        objects=""", """        for item in (*ITEMS,PARTIAL):
            folder=ART/'candidates'/item
            collect(read_json(folder/'registered-plan.json'))
            collect(read_json(folder/'providers-final.json'))
        collect(read_json(ART/'candidates'/PRESCREEN/'probe-plan.json'))
        collect(read_json(ART/'candidates'/PRESCREEN/'providers.json'))

        objects=""")
sub('Five formal native account bundles are separately archived and read back.',
    'Six complete native bundles and the original 04 seven-path partial bundle are separately archived and read back; 06 is zero-account prescreen.')
sub("""    refs += [session.reference(ART/'candidates'/item/'evaluation-receipt.json') for item in ITEMS]
""", """    refs += [session.reference(ART/'candidates'/item/'evaluation-receipt.json') for item in ITEMS]
    refs += [session.reference(ART/'candidates'/PARTIAL/'evaluation/artifact_bundle.json'),
             session.reference(ART/'candidates'/PRESCREEN/'prescreen-failure.json')]
""")
start=s.index("    conclusion=('AER243 completed five distinct")
end=s.index("    receipt=session.close_session",start)
s=s[:start]+"""    conclusion=('AER243 closed with five distinct economically reviewed complete comparisons under the unchanged contract: '
        'N=5, M=6, R=6, ready=true. Six complete nine-role native bundles were read back from NAS because original 04 '
        'failed required matched participation after seven native accounts; its seven originals were preserved, economically '
        'reviewed, signed-fill-corrected and separately archived, while linked 04-R1 repair produced the complete comparison '
        'without reclassifying the failed original. 01 retained the actual Base long-bond core around the exact AER242-02 style parent; '
        '02 added price nonconfirmation to exact AER242-03 attention parent; 03 tested gap/intraday style repricing; '
        '04-R1 tested equity-shock debt duration against matched fixed half bonds and AER228-04 near-neighbor history was corrected; '
        '05 tested consumer/health downside budgeting. 06 fixed raw 50/50 equity/debt failed pre-account 100-lot screening '
        'and remained unregistered with zero accounts; 07 separately froze a feasible raw 10/90 parameter variant of the fixed-equity '
        'relative equity-bond covariance tenor question, tested against fixed five-year bonds. All complete candidates have six-field '
        'reviews; no deployment-qualified replacement. Actual Base has independent native paths in every scenario. '
        'First-vintage PIT, exact opening capacity and prospective confirmation are unproven. Source, historical originals, '
        'six complete bundles, original seven-path partial, zero-account prescreen and support files have NAS SHA readback.')
"""+s[end:]
with P.open('w',encoding='utf-8',newline='') as handle: handle.write(s)
print('configured finalize.py')