import csv, hashlib, json
from pathlib import Path
import numpy as np
from scipy.special import expit
from sklearn.metrics import average_precision_score, brier_score_loss
from sklearn.metrics import confusion_matrix, precision_score, recall_score
root=Path(__file__).resolve().parents[3]
pred=root/'fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed/predictions_val.csv'
frozen=root/'evidence/finalizacion/RM-04/umbral_congelado.json'
out=root/'evidence/finalizacion/RM-04/decision_rule.json'
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
rule=json.loads(frozen.read_text(encoding='utf-8'))
t=float(rule['selected_threshold']); a=float(rule['calibrator_parameters']['a']); b=float(rule['calibrator_parameters']['b'])
y=[]; raw=[]
with pred.open(newline='',encoding='utf-8') as f:
    for row in csv.DictReader(f):
        if row['partition']=='val_confirm':
            y.append(int(row['y_true'])); raw.append(float(row['score']))
y=np.asarray(y,dtype=int); calibrated=expit(a*np.asarray(raw,dtype=float)+b); alerts=calibrated>=t
TP=int(np.sum((y==1)&alerts)); FP=int(np.sum((y==0)&alerts)); FN=int(np.sum((y==1)&~alerts)); TN=int(np.sum((y==0)&~alerts))
thresholds=(.05,.25,.50)
bands={'LOW':0,'MEDIUM':0,'HIGH':0,'CRITICAL':0}
for s in calibrated:
    bands['LOW' if s<.05 else 'MEDIUM' if s<.25 else 'HIGH' if s<.50 else 'CRITICAL']+=1
result={'id':'C-040/RM-04','status':'medicion_cerrada_en_laboratorio; politica_operativa_pendiente','rule':{'input':'score crudo del meta-modelo s08 sobre base e18 del run congelado','calibration':'Platt fijo RM-05: sigmoid(5.3678543658746705*score - 5.303467052034632)','score_to_band':'Aplicar a score Platt en laboratorio: LOW < 0.05; MEDIUM [0.05,0.25); HIGH [0.25,0.50); CRITICAL >= 0.50. La configuración desplegada v3.1.1 aplica esos límites al risk_score crudo y no carga este calibrador.','band_actions':{'LOW':'sin alerta; ANALYZED','MEDIUM':'sin alerta; no se asigna challenge/step-up no aprobado','HIGH':'genera alerta para revisión de analista; sin bloqueo automático','CRITICAL':'genera alerta para el mismo flujo de revisión HIGH; sin bloqueo automático'},'lab_alert':'score Platt >= umbral congelado; esto genera alertas dentro de MEDIUM y por tanto no reproduce la política operativa, que solo alerta HIGH/CRITICAL.'},'inputs':{'candidate_run':rule['candidate_run'],'candidate_config_hash':rule['candidate_config_hash'],'dataset_sha256':rule['dataset_sha256'],'prediction_sha256':rule['prediction_sha256'],'calibrator_sha256':rule['calibrator_sha256'],'confirm_prediction_source':str(pred.relative_to(root)),'confirm_partition_read_once_by_this_script':True,'sealed_test_used':False},'threshold':{'value':t,'selection_partition':'val_select','selection_n':rule['selection_n'],'selection_fraud':rule['selection_fraud'],'selection_metric':rule['threshold_selection_metric'],'selection_cost':{'amount':rule['selection_cost_assumed'],'currency':'USD (as encoded by project; business currency not validated)','label':'supuesto FP=$5/FN=$150'},'frozen_before_val_confirm':True,'frozen_file_sha256':sha(frozen)},'val_confirm':{'n':len(y),'fraud':int(y.sum()),'threshold':t,'tp':TP,'fp':FP,'fn':FN,'tn':TN,'alerts':TP+FP,'precision':float(precision_score(y,alerts,zero_division=0)),'recall':float(recall_score(y,alerts,zero_division=0)),'fpr':float(FP/(FP+TN)),'pr_auc':float(average_precision_score(y,calibrated)),'brier':float(brier_score_loss(y,calibrated)),'cost_assumed':int(5*FP+150*FN),'cost_definition':'FP=$5, FN=$150; supuesto no validado (C-039)'},'val_confirm_score_bands_laboratory_only':bands,'deployment_status':{'calibrator_loaded_by_service':False,'decision_rule_implemented_in_service':False,'operational_policy':'pendiente; servicio actual usa score crudo, threshold medium=0.05/high=0.25/critical=0.50, alerta solo HIGH/CRITICAL'},'decision_required':{'owner':'Producto y Riesgo (con Finanzas para coste)','question':'¿Se aprueba integrar el calibrador Platt de RM-05 y una regla de alertas para score calibrado >= 0.06146311185902115, o se mantiene la política actual de alertar solo HIGH/CRITICAL sobre score crudo?','until_decided':'No cambiar thresholds ni acciones del servicio.'},'code_sha256':{str(p.relative_to(root)):sha(p) for p in (Path(__file__),root/'fraud_detection_ml/src/risk/fusion.py',root/'fraud_detection_ml/src/inference/service.py',root/'fraud_detection_ml/configs/thresholds.json')}}
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps(result['val_confirm'],ensure_ascii=False))
