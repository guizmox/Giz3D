"""Static GLES 1.x command simplification for one context, no driver queries.

The sink exposes a .lines sequence and a .call(name, *args, **kwargs) method.
Retain only immutable state across generated control flow. If the optional
blend pair is enabled, every additive scope must explicitly restore ordinary
blending before its exit and after every externally emitted blend scope.
"""
class State:
    def __init__(self,img,*,alpha=None,blend=None,additive=(770,1)):
        self.img=img
        self.end=0
        self.known={}
        self.ready=False
        self.additive=False
        self.alpha=alpha
        self.blend=blend
        self.extra=additive

    def init(self):
        if self.ready: raise ValueError('State cache already initialized')
        if self.blend is not None:self.img.call('glBlendFunc',*self.blend)
        if self.alpha is not None:self.img.call('glAlphaFuncx',*self.alpha)
        self.ready=True

    def call(self,name,*args,**kw):
        if self.ready and self.alpha is not None and name=='glAlphaFuncx':
            if args!=self.alpha:raise ValueError('Invariant alpha test changed')
            return
        if self.ready and self.blend is not None and name=='glBlendFunc':
            if args not in (self.blend,self.extra):raise ValueError('Unsupported blend scope')
            if args==self.blend and not self.additive:return
            self.additive=args==self.extra
        # Treat register-based state changes and branch targets conservatively.
        if len(self.img.lines)!=self.end or name.startswith('egl'):self.known.clear()
        if name in ('glEnable','glDisable','glEnableClientState','glDisableClientState',
                    'glDepthMask','glDepthFunc','glBindTexture'):
            domain=name.replace('Disable','Enable')
            key=domain,args[0] if 'able' in name else None
            if not all(isinstance(a,int) for a in args):
                for known in tuple(self.known):
                    if known[0]==domain:self.known.pop(known)
            else:
                if self.known.get(key)==(name,args):return
                self.known[key]=(name,args)
        if name in ('glDeleteTextures','glActiveTexture','glClientActiveTexture'):self.known.clear()
        self.img.call(name,*args,**kw)
        self.end=len(self.img.lines)
