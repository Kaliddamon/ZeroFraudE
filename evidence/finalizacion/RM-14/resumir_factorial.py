import hashlib, json
from pathlib import Path
ROOT = Path(__file__).resolve().parents[3]
RUNS = Path(__file__).resolve().parent / 'runs_validos'
OUT = Path(__file__).resolve().parent / 'resumen_factorial.json'

def sha(path):
    h=hashlib.sha256()
    with open(path,'rb') as f:
        for b in iter(lambda:f.read(1<<20),b''): h.update(b)
    return h.hexdigest()

expected = {
 'velocity_si_cold_si': {'tx_count_24h','unique_merchants_24h','unique_countries_24h','is_cold_start'},
 'velocity_si_cold_no': {'tx_count_24h','unique_merchants_24h','unique_countries_24h'},
 'velocity_no_cold_si': {'is_cold_start'},
 'velocity_no_cold_no': set(),
}
files = ['src/experiment_lab/runner.py','src/experiment_lab/features.py','src/experiment_lab/training.py','src/experiment_lab/config.py','src/experiment_lab/ablation.py']
out={'id':'C-044/RM-14','design':'factorial velocity_24h x is_cold_start','selection':'min cost on val_select; FP=5 and FN=150 (assumption, not business-validated)','confirmation':'single val_confirm evaluation per valid arm','sealed_test':'not evaluated','valid_runs':[],'invalid_runs_retained':{'path':'runs/','reason':'first execution overwrote base exclusions; 26-feature manifests failed the predefined e18 contract and were excluded'},'source_sha256':{f:sha(ROOT/'fraud_detection_ml'/f) for f in files}}
for d in sorted(RUNS.iterdir()):
    if not d.is_dir(): continue
    r=json.loads((d/'run.json').read_text(encoding='utf-8'))
    m=json.loads((d/'metrics.json').read_text(encoding='utf-8'))
    arm=next((k for k in expected if k in r['name']),None)
    assert arm, r['name']
    fl=r['features']['feature_list']
    assert len(fl)==(19 if arm=='velocity_si_cold_si' else 18 if arm=='velocity_si_cold_no' else 16 if arm=='velocity_no_cold_si' else 15)
    assert set(fl)&{'tx_count_24h','unique_merchants_24h','unique_countries_24h','is_cold_start'}==expected[arm]
    c=m['val_confirm']['at_selected']; s=m['val_select']['at_selected']
    out['valid_runs'].append({'arm':arm,'run_id':r['run_id'],'run_json_sha256':sha(d/'run.json'),'metrics_json_sha256':sha(d/'metrics.json'),'config_hash':r['config_hash'],'git_sha':r['git_sha'],'seed':r['seed'],'environment':r['environment'],'dataset':r['dataset'],'partitions':{k:r['partitions']['partitions'][k]['n'] for k in ('train_fit','train_tail','val_select','val_confirm')},'features':fl,'feature_count':len(fl),'threshold_selected_val_select':m['thresholds']['selected'],'threshold_selection_metric':m['thresholds']['selection_metric'],'val_select_cost_assumed':s['total_cost'],'val_confirm':{k:c[v] for k,v in {'pr_auc':'pr_auc','brier':'brier_score','precision':'precision','recall':'recall','fpr':'false_positive_rate','tp':'true_positives','fp':'false_positives','fn':'false_negatives','tn':'true_negatives','cost_assumed':'total_cost'}.items()},'test':r['test_policy']})
OUT.write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(OUT)
