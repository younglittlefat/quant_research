"""Snapshot the lower bound of observable results at research freeze time."""
import pandas as pd


def prior_results_visible(records, *, lane, freeze_ts):
    """Rows carry lane, run_id, signed and published_at. A job store supplies the same fields."""
    cutoff = pd.to_datetime(freeze_ts, utc=True)
    if hasattr(records, 'connection'):
        store = records
        # Later reads also emit succeeded events. Use the first completion, never
        # the mutable job.updated_at, which can move beyond a subsequent freeze.
        with store.connection() as con, con.cursor() as cursor:
            cursor.execute(f"""SELECT j.run_id,
                    MIN(JSON_UNQUOTE(JSON_EXTRACT(e.body,'$.updated_at'))),
                    JSON_UNQUOTE(JSON_EXTRACT(j.body,'$.attestation.manifest.artifact_ref.sha256'))
                FROM {store.prefix}backtest_job j JOIN {store.prefix}backtest_job_event e
                  USING(environment,run_id)
                WHERE j.state='succeeded' AND JSON_UNQUOTE(JSON_EXTRACT(e.body,'$.state'))='succeeded'
                  AND JSON_UNQUOTE(JSON_EXTRACT(j.body,'$.attestation.manifest.lane'))=%s
                GROUP BY j.environment,j.run_id,j.sha256,
                    JSON_UNQUOTE(JSON_EXTRACT(j.body,'$.attestation.manifest.artifact_ref.sha256'))""", (lane,))
            records = [dict(lane=lane, run_id=run, published_at=stamp, artifact_sha256=sha, signed=True)
                       for run, stamp, sha in cursor.fetchall()]
    if isinstance(records, pd.DataFrame):
        records = records.to_dict('records')
    visible = []
    for row in records:
        if row['lane'] != lane or row.get('signed') not in (True, 1):
            continue
        published = pd.to_datetime(row['published_at'], utc=True)
        if published < cutoff:
            visible.append({**row, 'published_at': published.isoformat()})
    return sorted(visible, key=lambda row: (row['published_at'], row['run_id']))
