"""WinCE PCM and Gizmondo MAS independent volume, mute and suspension.

Levels 0..5 follow the six stereo DWORDs in the SDK MASG example. These are
game controls. waveOutSetVolume is only called on a valid stream handle, never
on the system-wide null handle. Enter hooks with mov lr,pc / b <hook>.
The host pumps neither stream during an external suspend. No per-sample gain
or additional operation is necessary on the normal render path.
"""
from .ce_image import words

LEVEL_MAX=5
STEP=0x33333333
MUSIC=0
EFFECTS=4
MAS_GAIN=8
PCM_GAIN=12
SUSPENDED=16
MAS_PAUSED=20

def settings(add, music=LEVEL_MAX, effects=LEVEL_MAX):
    if any(type(i) is not int or not 0<=i<=LEVEL_MAX for i in (music,effects)):
        raise ValueError('Expected integer volume 0..5')
    return add(words(music,effects,music*STEP,effects*STEP,0,0))

def stream_gain(emit,call,levels,handle,label):
    """Apply gain after a successful waveOutOpen. Caller reloads r0 if needed."""
    emit(f''' ldr r0, ={handle}
 ldr r0,[r0]
 cmp r0,#0
 beq {label}
 ldr r1, ={levels+PCM_GAIN}
 ldr r1,[r1]''')
    call('waveOutSetVolume','r0','r1')
    emit(label+':')

def controls(emit,call,pool,*,levels,mute,mas,ioctl,pcm,ui,on_suspend=None):
    """Emit once per app. pcm and ui point to open PCM handles or zero words.

    applyAudio21 reads the two selected levels, muteAudio21 toggles a game
    mute without overwriting levels. suspendAudio21 and resumeAudio21 are
    idempotent and preserve the mute bit across a shell round trip.
    """
    def begin():
        # Keep DeviceIoControl's four stack parameters free.
        emit(' sub sp,sp,#24\n str lr,[sp,#20]')
    def done():
        emit(' ldr lr,[sp,#20]\n add sp,sp,#24\n bx lr')
    pool()
    for active,tag,api in [(1,'suspend','waveOutPause'),(0,'resume','waveOutRestart')]:
        emit(f'''{tag}Audio21:
 ldr r1, ={levels+SUSPENDED}
 ldr r0,[r1]
 cmp r0,#{active}
 beq audioNoChange21
 mov r0,#{active}
 str r0,[r1]''')
        begin()
        if active and on_suspend is not None:
            emit(' mov lr,pc\n b '+on_suspend)
        for handle,n in [(pcm,'PCM'),(ui,'Cue')]:
            emit(f''' ldr r0, ={handle}
 ldr r0,[r0]
 cmp r0,#0
 beq {tag}{n}Done21''')
            call(api,'r0')
            emit(f'{tag}{n}Done21:')
        emit(' b syncAudio21')
    emit(f'''audioNoChange21:
 bx lr
muteAudio21:
 ldr r1, ={mute}
 ldr r0,[r1]
 eor r0,r0,#1
 str r0,[r1]
applyAudio21:''')
    begin()
    emit(f'''syncAudio21:
 ldr r0, ={mute}
 ldr r0,[r0]
 ldr r1, ={levels}
 ldr r2, ={STEP}''')
    for src,dst in [(MUSIC,MAS_GAIN),(EFFECTS,PCM_GAIN)]:
        emit(f''' ldr r3,[r1,#{src}]
 cmp r3,#{LEVEL_MAX}
 movhi r3,#{LEVEL_MAX}
 str r3,[r1,#{src}]
 cmp r0,#0
 movne r3,#0
 mul r12,r3,r2
 str r12,[r1,#{dst}]''')
    stream_gain(emit,call,levels,pcm,'volumePcmDone21')
    stream_gain(emit,call,levels,ui,'volumeUiDone21')
    emit(f''' ldr r1, ={mas}
 ldr r0,[r1]
 cmp r0,#0
 ldrne r0,[r1,#4]
 cmp r0,#0
 beq endAudio21''')
    # OEMINC.H. SETVOLUME takes an input address, unlike GETVOLUME.
    ioctl(1034,levels+MAS_GAIN,4)
    emit(f''' ldr r1, ={levels}
 ldr r0,[r1,#{MAS_GAIN}]
 ldr r2,[r1,#{SUSPENDED}]
 cmp r0,#0
 moveq r2,#1
 ldr r3,[r1,#{MAS_PAUSED}]
 cmp r2,r3
 beq endAudio21
 cmp r2,#0
 beq masResume21''')
    ioctl(1024)
    emit(' mov r2,#1\n b masUpdate21\nmasResume21:')
    ioctl(1026)
    emit(f''' mov r2,#0
masUpdate21:
 cmp r0,#0
 ldr r1, ={levels}
 strne r2,[r1,#{MAS_PAUSED}]
endAudio21:''')
    done()
    pool()
