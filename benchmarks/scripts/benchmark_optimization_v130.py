from __future__ import annotations
import gc, json, linecache, statistics, sys, time, types

from python_extensions import enable_goto, enable_switch, switch, case, inline_function, inline_calls, partial, specialize, hotpath


def median_ns(samples):
    return statistics.median(samples)


def time_construct(factory, loops=30):
    values=[]
    for _ in range(loops):
        gc.collect()
        start=time.perf_counter_ns(); factory(); values.append(time.perf_counter_ns()-start)
    return median_ns(values)


def exec_source(source, name, filename='<v130-bench>'):
    linecache.cache[filename]=(len(source),None,source.splitlines(True),filename)
    ns={'switch':switch,'case':case}
    exec(compile(source, filename, 'exec'), ns)
    return ns[name]

# goto
GOTO_SOURCE='''def goto_raw(n):\n    total = 0\n    label .loop\n    if n <= 0:\n        goto .done\n    total += n\n    n -= 1\n    goto .loop\n    label .done\n    return total\n'''
SWITCH_SOURCE='''def switch_raw(value):\n    with switch(value):\n        if case(0): return 10\n        if case(1): return 11\n        if case(2): return 12\n        if case(3): return 13\n        if case(4): return 14\n        if case(5): return 15\n        if case(6): return 16\n        if case(7): return 17\n        if case(): return -1\n'''

def make_goto(): return enable_goto(exec_source(GOTO_SOURCE,'goto_raw'))
def make_switch():
    f=exec_source(SWITCH_SOURCE,'switch_raw')
    return enable_switch(mode='auto',source=SWITCH_SOURCE)(f)

def helper(x):
    a=x+1; b=a*2; return b+3
helper=inline_function(register_only=True)(helper)

def caller_template(x): return helper(x)
def make_inline():
    f=types.FunctionType(caller_template.__code__, globals(), 'caller_template')
    return inline_calls(policy='always', shared_regions=False)(f)

def partial_template(x, mode='safe'):
    if mode=='fast': return x*2+1
    return x-1

def make_partial(): return partial(partial_template, mode='fast')

def spec_template(x, mode='safe'):
    if type(x) is int and mode=='fast': return x*2+1
    return x-1

def fresh_spec(): return types.FunctionType(spec_template.__code__, globals(), 'spec_template', spec_template.__defaults__)
def make_spec(): return specialize(constants={'mode':'fast'}, types={'x':int}, policy='always')(fresh_spec())
def make_hot(): return hotpath(threshold=64,max_variants=1,constants=('mode',),types=False,policy='always',backend='wrapper')(fresh_spec())

construction={
 'goto': time_construct(make_goto),
 'switch_auto': time_construct(make_switch),
 'inline': time_construct(make_inline),
 'partial': time_construct(make_partial),
 'specialize': time_construct(make_spec, loops=20),
 'hotpath': time_construct(make_hot),
}

# Warm-up profiling tax with promotion disabled by unreachable threshold during timed window.
hot=hotpath(threshold=1_000_000,max_variants=1,constants=('mode',),types=False,policy='always',backend='wrapper')(fresh_spec())
for _ in range(2000): hot(7,'fast')
N=150_000
start=time.perf_counter_ns()
for _ in range(N): hot(7,'fast')
hotpath_profile_ns=(time.perf_counter_ns()-start)/N

# representative steady state
steady={}
def bench_call(fn, arg_factory, loops=250_000):
    for i in range(5000): fn(*arg_factory(i))
    start=time.perf_counter_ns()
    acc=0
    for i in range(loops):
        value=fn(*arg_factory(i)); acc += value if isinstance(value,int) else 0
    elapsed=time.perf_counter_ns()-start
    return elapsed/loops, acc

g=make_goto(); steady['goto']=bench_call(g, lambda i:(8,))[0]
sw=enable_switch(mode='portable',source=SWITCH_SOURCE)(exec_source(SWITCH_SOURCE,'switch_raw')); steady['switch_portable']=bench_call(sw,lambda i:(i&7,))[0]
try:
    sn=enable_switch(mode='fast',live_engine='native',source=SWITCH_SOURCE)(exec_source(SWITCH_SOURCE,'switch_raw')); steady['switch_native']=bench_call(sn,lambda i:(i&7,))[0]
except Exception:
    steady['switch_native']=None
inl=make_inline(); steady['inline']=bench_call(inl,lambda i:(i&255,))[0]
pa=make_partial(); steady['partial']=bench_call(pa,lambda i:(i&255,))[0]
sp=make_spec(); steady['specialize']=bench_call(sp,lambda i:(i&255,'fast'))[0]
hp=hotpath(threshold=4,max_variants=1,constants=('mode',),types=False,policy='always',backend='wrapper')(fresh_spec())
for _ in range(8): hp(3,'fast')
steady['hotpath_promoted']=bench_call(hp,lambda i:(i&255,'fast'))[0]

print(json.dumps({'construction_ns':construction,'hotpath_profile_ns':hotpath_profile_ns,'steady_ns':steady},sort_keys=True))
