import hashlib, json
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from scipy.special import expit

root=Path(__file__).resolve().parents[3]
measurement=root/'evidence/finalizacion/medicion_C041_platt_s08_e18.json'
run_dir=root/'fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed'
pred=run_dir/'predictions_val.csv'
outdir=root/'evidence/finalizacion/RM-05'
sha=lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
m=json.loads(measurement.read_text(encoding='utf-8'))
a=m['candidato_canonico']['platt']['a']; b=m['candidato_canonico']['platt']['b']
model=LogisticRegression(C=1.0)
model.classes_=np.array([0,1],dtype=np.int64)
model.coef_=np.array([[a]],dtype=np.float64)
model.intercept_=np.array([b],dtype=np.float64)
model.n_features_in_=1
model.n_iter_=np.array([0],dtype=np.int32)
cal=outdir/'platt_s08_e18.joblib'
joblib.dump(model,cal)
loaded=joblib.load(cal)
probe=np.asarray([[-1.0],[0.0],[0.5],[1.0]],dtype=np.float64)
if not np.allclose(loaded.predict_proba(probe)[:,1],expit(a*probe[:,0]+b),rtol=0,atol=1e-15):
    raise RuntimeError('El calibrador serializado no reproduce sigmoid(a*x+b).')
frame=pd.read_csv(pred)
distributions={}
for part in ('val_select','val_confirm'):
    scores=frame.loc[frame.partition.eq(part),'score'].to_numpy(dtype=float)
    calibrated=expit(a*scores+b)
    def summary(x):
        return {'n':int(len(x)),'min':float(np.min(x)),'max':float(np.max(x)),'mean':float(np.mean(x)),'std':float(np.std(x)),'quantiles':{str(q):float(np.quantile(x,q)) for q in (0,.01,.05,.25,.5,.75,.95,.99,1)},'equal_width_10_bin_counts':[int(v) for v in np.histogram(x,bins=np.linspace(0,1,11))[0]]}
    distributions[part]={'raw':summary(scores),'after_platt':summary(calibrated)}
record={'id':'C-041/RM-05','candidate_run':'s08_meta_logistic_oof__63aa74ef74ed','dataset_sha256':m['dataset_sha256'],'prediction_file_sha256':sha(pred),'measurement_json_sha256_before_update':sha(measurement),'calibrator':{'path':'evidence/finalizacion/RM-05/platt_s08_e18.joblib','sha256':sha(cal),'format':'joblib sklearn.linear_model.LogisticRegression','sklearn_version':__import__('sklearn').__version__,'C':1.0,'a':float(a),'b':float(b),'fit_partition':'val_select','test_used':False},'score_distributions':distributions,'diagnostic':'val_confirm calibrado: 2799/3064 (91.35%) en bin [0,0.1); bins [0.6,1] vacíos según la medición. La transformación concentra scores bajos; es diagnóstico y requiere validación de shift/serving antes de promoción.','verification':'Joblib cargado en el venv y predict_proba reprodujo sigmoid(a*x+b) en cuatro puntos sintéticos de control; no se usaron etiquetas ni se recalibró.'}
(outdir/'distribucion_scores.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
m['candidato_canonico']['score_distributions_file']='evidence/finalizacion/RM-05/distribucion_scores.json'
m['candidato_canonico']['calibrator_file']='evidence/finalizacion/RM-05/platt_s08_e18.joblib'
m['candidato_canonico']['calibrator_sha256']=sha(cal)
m['candidato_canonico']['score_distribution_diagnostic']=record['diagnostic']
measurement.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'calibrator_sha256':sha(cal),'measurement_json_sha256':sha(measurement),'prediction_sha256':sha(pred),'score_distributions':{k:{'raw':v['raw'],'after_platt':v['after_platt']} for k,v in distributions.items()}},ensure_ascii=False))

