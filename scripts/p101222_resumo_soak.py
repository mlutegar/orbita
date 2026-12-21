import json,sys
d=sys.argv[1]
r=json.load(open(d+'/resultado.json'))
print('minutos',r['minutes'],'runs',r['stats']['runs'],'erros_http',r['erros_http'])
print('invariantes nao zero:',{k:v for k,v in r['invariantes'].items() if v and k!='eventos_sse_duplicados' and k!='erros_do_agente_detalhe'})
for k in ('R prompts_list','R runs_list_project','runs_list','report_forward','report_retry','report_dismiss','prompt_create','exec_prepare','exec_opened','exec_sent','config','send'):
    v=r['latencia_s'].get(k)
    if v: print(f"{k:22} n={v['n']:5} p50={v['p50']*1000:8.0f}ms p95={v['p95']*1000:8.0f}ms max={v['max']*1000:8.0f}ms")
print('finalize_s',r['finalize_s'],'rss',r['rss_mb'])
t=json.load(open(d+'/trace/trace.json'))
print('POOL WAIT',t['pool_wait_ms'],'LOOP',t['loop_lag_ms'])
for o,v in sorted(t['ops'].items(), key=lambda kv:-kv[1]['total']['p95'])[:6]:
    print(f"  srv {o[:45]:45} n={v['n']:5} p50={v['total']['p50']:7.0f} p95={v['total']['p95']:7.0f} max={v['total']['max']:7.0f} | pool95={v['pool']['p95']:7.0f} lockw95={v['lock_wait']['p95']:6.0f} hold95={v['hold']['p95']:5.0f} 5xx={v['status5xx']}")
