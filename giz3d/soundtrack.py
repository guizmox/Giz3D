"""One CE waveOut stream. Mix four samples per ADD with guaranteed byte headroom."""
from giz3d.hog import asset
from .audio import pcm_format
from .ce_image import words

BLOCK = 512
RATE = 11025


class Soundtrack:
    """Unsigned 8-bit mono chunks. One loop plus a retriggerable effect voice."""
    def __init__(self, music, **effects):
        if not music or len(music)%BLOCK or any(not v for v in effects.values()):
            raise ValueError("Use a complete loop of 512-sample blocks and non-empty cues")
        self.tracks = dict(loop=music, **effects)

    def start(self, image):
        e,c,add = image.emit,image.call,image.add
        self.has_idle = False
        self.base = add(bytes(28))  # handle, current slot, music, effect, effect end
        self.slots = add(bytes(96))
        for i in range(3):
            image.store(self.slots+i*32,add(bytes(BLOCK)),BLOCK)
        self.silence = add(bytes([64])*BLOCK)
        self.data = {}
        for name,raw in self.tracks.items():
            samples = bytes(x//2 for x in raw)+bytes([64])*(-len(raw)%BLOCK)
            a = asset(image,name+'.u8',samples)
            self.data[name] = (a,a+len(samples))
        image.store(self.base+4,self.slots,self.data['loop'][0])
        c('waveOutOpen',self.base,-1,add(pcm_format(RATE,8)),0,0,0)
        e(f""" cmp r0,#0
 ldr r1, ={self.base}
 movne r0,#0
 strne r0,[r1]
 bne soundReady""")
        for i in range(3):
            self.handle(e)
            c('waveOutPrepareHeader','r0',self.slots+i*32,32)
            e(' cmp r0,#0\n bne soundAbort')
        e(' b soundReady\nsoundAbort:')
        self.close(image,'Abort')
        e('soundReady:')
        image.pool()

    def handle(self,e):
        e(f' ldr r0, ={self.base}\n ldr r0,[r0]')

    def switch(self, image, mode):
        n = len(image.lines)
        self.handle(image.emit)
        image.emit(f' cmp r0,#0\n beq skipWave{n}')
        image.call('waveOut'+mode,'r0')
        image.emit(f'skipWave{n}:')

    def cue(self,image,name):
        a,end = self.data[name]
        image.emit(f""" ldr r0, ={self.base}
 ldr r1, ={a}
 str r1,[r0,#12]
 ldr r1, ={end}
 str r1,[r0,#16]""")

    def idle_voice(self,image,names):
        """Select a fallback loop by r0 index, leaving one-shot cues intact.

        Loops with quiet block edges can change at the next mixed block.
        Other loops finish before switching, as with arbitrary imported PCM.
        """
        self.has_idle=True
        names=tuple(names)
        table=image.add(words(*(v for name in names for v in self.data[name])))
        image.emit(f""" ldr r1, ={table}
 add r1,r1,r0,lsl #3
 ldmia r1,{{r2,r3}}
 ldr r1, ={self.base+20}""")
        def quiet(raw):
            return len(raw)%BLOCK==0 and all(abs(v-128)<=2 for edge in (0,BLOCK-1)
                                             for v in raw[edge::BLOCK])
        if all(quiet(self.tracks[name]) for name in names):
            # An effect has its own end pointer. Only drop the old motor cursor
            # when switching loops and that loop is the active voice.
            label=f'idleSelected{len(image.lines)}'
            image.emit(f""" ldr r12,[r1,#4]
 cmp r12,r3
 beq {label}
 ldr lr,[r1,#-4]
 cmp lr,r12
 moveq lr,#0
 streq lr,[r1,#-8]
{label}:""")
        image.emit(' stmia r1,{r2,r3}')

    def pump(self,image):
        e,c=image.emit,image.call
        a,end=self.data['loop']
        fallback=(""" ldreq r1,[r9,#20]
 ldreq r2,[r9,#24]
 streq r2,[r9,#16]""" if self.has_idle else
                  f' ldreq r1, ={self.silence}\n beq mixStart')
        # At most three prepared blocks, in submission order. Preserve r8 and r11.
        e(f""" ldr r9, ={self.base}
 ldr r0,[r9]
 cmp r0,#0
 beq waveDone
 mov r10,#3
waveNext:
 ldr r1,[r9,#4]
 ldr r0,[r1,#16]
 tst r0,#16
 bne waveDone
 ldr r12,[r1]
 ldr r0,[r9,#8]
 add r1,r0,#{BLOCK}
 ldr r2, ={end}
 cmp r1,r2
 ldreq r1, ={a}
 str r1,[r9,#8]
 ldr r1,[r9,#12]
 cmp r1,#0
{fallback}
 add r2,r1,#{BLOCK}
 ldr r3,[r9,#16]
 cmp r2,r3
 moveq r2,#0
 str r2,[r9,#12]
mixStart:
 add lr,r0,#{BLOCK}
mixWords:
 ldr r2,[r0],#4
 ldr r3,[r1],#4
 add r2,r2,r3
 str r2,[r12],#4
 cmp r0,lr
 blt mixWords
 ldr r0,[r9]
 ldr r1,[r9,#4]""")
        c('waveOutWrite','r0','r1',32)
        e(f""" cmp r0,#0
 bne waveDone
 ldr r0,[r9,#4]
 add r0,r0,#32
 ldr r1, ={self.slots+96}
 cmp r0,r1
 ldreq r0, ={self.slots}
 str r0,[r9,#4]
 subs r10,r10,#1
 bne waveNext
waveDone:""")
        image.pool()

    def close(self,image,tag='Exit'):
        e,c=image.emit,image.call
        self.handle(e)
        e(f' cmp r0,#0\n beq waveClosed{tag}')
        c('waveOutReset','r0')
        for i in range(3):
            self.handle(e)
            c('waveOutUnprepareHeader','r0',self.slots+i*32,32)
        self.handle(e)
        c('waveOutClose','r0')
        e(f' ldr r1, ={self.base}\n mov r0,#0\n str r0,[r1]\nwaveClosed{tag}:')
