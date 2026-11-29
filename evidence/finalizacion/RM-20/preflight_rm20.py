import hashlib,json
from pathlib import Path
root=Path(__file__).resolve().parents[3]
paths={
 'runtime_service':'fraud_detection_ml/src/inference/service.py',
 'runtime_fusion':'fraud_detection_ml/src/risk/fusion.py',
 'runtime_config':'fraud_detection_ml/configs/pipeline.yaml',
 'runtime_thresholds':'fraud_detection_ml/configs/thresholds.json',
 'release_feature_manifest':'fraud_detection_ml/artifacts/3.0.0/feature_config.json',
 'release_base_model':'fraud_detection_ml/artifacts/3.0.0/fraud_model.joblib',
 'release_if_model':'fraud_detection_ml/artifacts/3.0.0/anomaly_model.joblib',
 'candidate_run_manifest':'fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed/run.json',
 'candidate_validation_predictions':'fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed/predictions_val.csv',
 'platt_measurement':'evidence/finalizacion/medicion_C041_platt_s08_e18.json',
 'platt_calibrator':'evidence/finalizacion/RM-05/platt_s08_e18.joblib',
}
hashes={}
for k,v in paths.items():
 p=root/v
 hashes[k]={'path':v,'exists':p.exists(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest() if p.is_file() else None}
run=root/paths['candidate_run_manifest']
runj=json.loads(run.read_text(encoding='utf-8'))
config=json.loads((root/paths['release_feature_manifest']).read_text(encoding='utf-8'))
result={
 'id':'C-042/RM-18/RM-20','status':'BLOQUEADO_DEPENDENCIA_RUNTIME','date':'2026-11-29',
 'candidate':{'name':'s08@e18','run_id':runj['run_id'],'config_hash':runj['config_hash'],'base_features':runj.get('features',{}).get('feature_list'),'dataset_sha256':runj['dataset']['sha256'],'seed':runj['seed']},
 'preflight':{'runtime_loads_meta_model':False,'candidate_run_dir_contains_persisted_meta_model':any(p.name.lower() in ('meta_model.joblib','fusion_model.joblib','s08_meta_model.joblib') for p in (root/'fraud_detection_ml/experiments/lab_runs/s08_meta_logistic_oof__63aa74ef74ed').iterdir()),'release_artifacts':sorted(p.name for p in (root/'fraud_detection_ml/artifacts/3.0.0').iterdir() if p.is_file()),'release_feature_count':len(config),'release_feature_manifest_sha256':hashes['release_feature_manifest']['sha256'],'service_loader_findings':'FraudDetectionService.load_from_artifacts loads fraud model, anomaly model, encoder/imputer/scaler and builds RiskFusionEngine.from_config; no persisted s08 meta-model or Platt load path. RiskFusionEngine is static weighted fusion from config.',
  'missing_dependencies':['Persistible meta-model s08 exacto para el candidato; ruta/version/hash ausentes en runtime manifest.','Integración de s08 en FraudDetectionService con contrato de entradas logit(fraud_probability), anomaly_score, behavioral_deviation, is_cold_start.','Manifiesto único de release que asocie modelo base e18, meta-modelo, preprocesado, calibrador RM-05 y código.','Métrica por componente y ruta HTTP del candidato integrado.'],
  'platt_calibrator_loaded_by_runtime':False,
  'latency_measurement_started':False,'latency_results':None,'requests_sent':0,'test_labels_used':False,
  'reason_to_stop':'No ejecutar una carga sobre e18/3.0.0: no satisface el criterio s08@e18. Reanudar solo después de persistir e integrar el meta-modelo exacto y publicar manifiesto de hashes.'},
 'hashes':hashes}
out=root/'evidence/finalizacion/RM-20/preflight_bloqueo.json'
out.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(out)
print(json.dumps({'candidate_model_persisted':result['preflight']['candidate_run_dir_contains_persisted_meta_model'],'release_artifacts':result['preflight']['release_artifacts'],'release_feature_count':result['preflight']['release_feature_count'],'hashes':{k:v['sha256'] for k,v in hashes.items()}},ensure_ascii=False))
