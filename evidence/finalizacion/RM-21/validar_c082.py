import hashlib,json,subprocess
from pathlib import Path
root=Path(__file__).resolve().parents[3]
ev=root/'evidence/release_unico'
manifest=json.loads((ev/'traza_00_manifiesto.json').read_text(encoding='utf-8'))
method=json.loads((ev/'rendimiento_00_metodo.json').read_text(encoding='utf-8'))
results=json.loads((ev/'rendimiento_01_resultados.json').read_text(encoding='utf-8'))
sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
commit=manifest['commit_head']
def blob(path):
    return subprocess.check_output(['git','show',f'{commit}:{path}'],cwd=root)
app=blob('fraud_detection_ml/src/inference/app.py').decode('utf-8')
service=blob('fraud_detection_ml/src/inference/service.py').decode('utf-8')
assert method['commit_head']==commit
assert method['sha256_dataset']==manifest['sha256_dataset']
assert 'sin cambios de codigo ni de imagenes' in method['misma_huella_que_traza']
assert 'run_in_executor' in app
assert 'atexit.register(svc.save_profiles)' in service and 'def save_profiles' in service
levels=results['niveles']
assert [x['concurrencia'] for x in levels]==[1,5,10]
assert all(x['solicitudes_enviadas']==240 and x['solicitudes_completadas']==240 and x['errores']==0 for x in levels)
record={'id':'C-043/C-082','status':'CERRADO_para_release_y_alcance_medido','scope':'capacidad integrada backend+ML tras desacoplar trabajo bloqueante, release 3.0.0','manifest_path':'evidence/release_unico/traza_00_manifiesto.json','method_path':'evidence/release_unico/rendimiento_00_metodo.json','results_path':'evidence/release_unico/rendimiento_01_resultados.json','raw_path':'evidence/release_unico/rendimiento_02_crudos.json','manifest_sha256':sha(ev/'traza_00_manifiesto.json'),'method_sha256':sha(ev/'rendimiento_00_metodo.json'),'results_sha256':sha(ev/'rendimiento_01_resultados.json'),'raw_sha256':sha(ev/'rendimiento_02_crudos.json'),'commit':commit,'image_digests':manifest['digests_imagenes'],'dataset_sha256':manifest['sha256_dataset'],'checks':{'same_commit_manifest_method':True,'same_code_and_images_between_trace_and_load':True,'backend_ml_endpoint':'POST /api/v1/transactions','run_in_executor_in_measured_commit':True,'persistence_change_in_measured_commit':True,'fresh_database_per_level':True,'warmup_requests_per_level_excluded':20,'requests_per_concurrency':240,'errors_all_levels':0,'timeouts_reported':False},'code_blob_sha256':{'app.py':hashlib.sha256(blob('fraud_detection_ml/src/inference/app.py')).hexdigest(),'service.py':hashlib.sha256(blob('fraud_detection_ml/src/inference/service.py')).hexdigest()},'results':[{k:x[k] for k in ('concurrencia','solicitudes_enviadas','solicitudes_completadas','errores','segundos_pared','throughput_solicitudes_por_segundo','p50_ms','p95_ms','max_ms')} for x in levels],'limits':['modelo 3.0.0, no s08@e18','un nodo','una repetición breve por nivel','no constituye capacidad sostenida de producción','el método no registra timeouts como campo independiente'], 's08_scope_gap':'s08@e18 no está integrado al runtime; C-042/RM-20 documenta la dependencia del meta-modelo. No se repitió carga 3.0.0.'}
(root/'evidence/finalizacion/RM-21/validacion_C082.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
print(json.dumps({'commit':commit,'levels':record['results'],'app_blob_sha256':record['code_blob_sha256']['app.py'],'service_blob_sha256':record['code_blob_sha256']['service.py']},ensure_ascii=False))
