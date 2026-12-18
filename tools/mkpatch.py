import sys,difflib,hashlib,lzma,base64,json
old,new,target,name=sys.argv[1:5]
a=open(old).read().splitlines(True);b=open(new).read().splitlines(True)
ops=[(i1,i2,b[j1:j2]) for t,i1,i2,j1,j2 in difflib.SequenceMatcher(None,a,b,autojunk=False).get_opcodes() if t!='equal']
md=lambda x:hashlib.md5(''.join(x).encode()).hexdigest()
prog=f'''import hashlib,json,sys
P={target!r};ops=json.loads({json.dumps(json.dumps(ops))})
a=open(P).read().splitlines(True)
if hashlib.md5(''.join(a).encode()).hexdigest()!={md(a)!r}:sys.exit("pre md5 mismatch")
for i1,i2,rep in reversed(ops):a[i1:i2]=rep
s=''.join(a)
if hashlib.md5(s.encode()).hexdigest()!={md(b)!r}:sys.exit("post md5 mismatch")
open(P+'.bak-{name}','w').write(open(P).read());open(P,'w').write(s);print("patched",P,{md(b)!r})
'''
blob=base64.b64encode(lzma.compress(prog.encode(),format=lzma.FORMAT_XZ)).decode()
print(f"echo -n '{blob}' | base64 -d | xz -d > /root/apply_{name}.py && python3 /root/apply_{name}.py")
