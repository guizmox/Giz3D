"""Share repeated constant GLES calls. Original BL still owns LR, helper tail calls import."""
import re
from collections import Counter
def compact(source):
 pattern=re.compile(r'^ @ (gl\w+)\n((?: ldr r[0-3], =\d+\n){1,4}) \.word [^\n]+ @ bl \1$',re.M)
 count=Counter(pattern.findall(source))
 labels={k:f'.Lfixed{i}' for i,(k,n) in enumerate(count.items()) if n>=3}
 def repl(m):
  name=labels.get(m.groups())
  return f' .word 0xeb000000 | ((({name} - . - 8) >> 2) & 0xffffff) @ fixed {m[1]}' if name else m[0]
 return pattern.sub(repl,source)+''.join(f'{label}:\n{args} b .Lapi_{api}\n' for (api,args),label in labels.items())+' .ltorg\n'
