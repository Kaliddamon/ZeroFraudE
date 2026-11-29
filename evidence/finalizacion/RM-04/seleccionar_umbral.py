import csv, hashlib, json, math
from pathlib import Path
from scipy.special import expit

root=Path(__file__).resolve().parents[3]
pred=root/'fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed/predictions_val.csv'
measurement=root/'evidence/finalizacion/medicion_C041_platt_s08_e18.json'
out=root/'evidence/finalizacion/RM-04/umbral_congelado.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads(measurement.read_text(encoding='utf-8'))['candidato_canonico']
a=float(m['platt']['a']); b=float(m['platt']['b'])
y=[]; scores=[]
with pred.open(newline='',encoding='utf-8') as f:
    for row in csv.DictReader(f):
        if row['partition']=='val_select':
            y.append(int(row['y_true'])); scores.append(float(expit(a*float(row['score'])+b)))
# Evaluate all observed cut points plus just above max; ties keep first (lowest threshold).
thresholds=sorted(set(scores))
best=None
for t in thresholds:
    tp=fp=fn=tn=0
    for truth,score in zip(y,scores):
        alert=score>=t
        if truth and alert: tp+=1
        elif not truth and alert: fp+=1
        elif truth: fn+=1
        else: tn+=1
    cost=5*fp+150*fn
    if best is None or cost<best['cost']:
        best={'threshold':t,'tp':tp,'fp':fp,'fn':fn,'tn':tn,'cost':cost}
record={'id':'C-040/RM-04','status':'laboratorio_umbral_congelado_pre_val_confirm','candidate_run':'s08_meta_logistic_oof__63aa74ef74ed','candidate_config_hash':'bc3b7c0c97e3f61447465a2658021aacc306cfdc83bc493dc9856449b023f066','dataset_sha256':'c031d4b8b458aa762e4dff987382b890616e5e19551605e5c57c2c32688ad3e2','prediction_sha256':sha(pred),'calibrator_sha256':sha(root/'evidence/finalizacion/RM-05/platt_s08_e18.joblib'),'calibrator_parameters':{'a':a,'b':b},'selection_partition':'val_select','selection_n':len(y),'selection_fraud':sum(y),'score_definition':'sigmoid(a * raw_s08_score + b); calibrador Platt congelado de RM-05','cost_assumption':{'fp':5,'fn':150,'validated_business_cost':False},'threshold_selection_metric':'min 5*FP + 150*FN','selected_threshold':best['threshold'],'selection_confusion':{k:best[k] for k in ('tp','fp','fn','tn')},'selection_cost_assumed':best['cost'],'frozen_before_val_confirm':True,'val_confirm_opened_by_this_script':False,'bands_reference':{'policy_version':'3.1.1','thresholds_on_risk_score':{'medium':0.05,'high':0.25,'critical':0.50},'band_of_selected_threshold':'LOW' if best['threshold']<0.05 else 'MEDIUM' if best['threshold']<0.25 else 'HIGH' if best['threshold']<0.50 else 'CRITICAL'},'implementation_scope':'laboratorio; inference service uses raw risk_score, does not load RM-05 Platt artifact; no product action is changed'}
out.write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'threshold':best['threshold'],'selection_cost_assumed':best['cost'],'selected_band':record['bands_reference']['band_of_selected_threshold'],'n':len(y),'fraud':sum(y)},ensure_ascii=False))

