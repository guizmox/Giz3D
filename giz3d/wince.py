"""Reusable WinCE 4.2 + GLES 1 launch and shutdown for the handheld.

Call start() at the start of the image and finish() at the exit label.
Register r4 holds the EGL display, r5 the surface, r6 the context and r7
the window until shutdown. The outer frame reserves 32 bytes of stack
scratch. The state block holds the mutex, four registered window messages,
exit code, two application words, optional SD event and one spare word.
"""
from pathlib import Path
from .ce_image import words
import json

# Gizmondo Developer's Guide §2.6, p.9. These are the normalized VKs
# consumed by the game after keycode() maps left Shift and Control.
class GizKeys:
    LEFT_SHOULDER=9    # VK_TAB
    RIGHT_SHOULDER=27  # VK_ESCAPE
    FORWARD=16         # VK_LSHIFT -> VK_SHIFT
    REWIND=32          # VK_SPACE
    PLAY=13            # VK_RETURN
    STOP=17            # VK_LCONTROL -> VK_CONTROL


def ordinals():
    return json.loads(Path(__file__).with_name('ce420.json').read_text())

def start(image,call,title,width=320,height=240,*,services=None):
    if not title or '\x00' in title or min(width,height)<=0:raise ValueError('invalid window')
    emit,add,store,pool=image.emit,image.add,image.store,image.pool
    def wide(s):return add((s+'\0').encode('utf-16le'))
    msg=add(bytes(40));wc=add(bytes(40));name=wide(title);cfg=add(bytes(16))
    attr=add(words(0x3024,5,0x3023,6,0x3022,5,0x3025,16,0x3033,4,0x3038))
    emit('.syntax unified\n.arm\n.text\nentry:\n @ ARM mov lr,lr then branch. Thumb B +28 reaches BX PC at byte 32.\n .word 0xe1a0e00e\n b arm_start\n .space 24\n .word 0x46c04778\narm_start:\n sub sp,sp,#32')
    from .gizmondo import shell_open
    savedRegs,shell=shell_open(emit,call,add,pool,wide,title+'MUTEX','cleanReturn',reserved=20)
    call('GetModuleHandleW',0)
    emit(' mov r7,r0\n ldr r1, =%d\n str r7,[r1,#16]\n adr r2,wndproc\n str r2,[r1,#4]'%wc)
    store(wc+36,name)
    call('RegisterClassW',wc,check=True)
    call('CreateWindowExW',0,name,name,0x86000000,0,0,width,height,0,0,'r7',0,check=True)
    emit(' mov r7,r0')
    call('ShowWindow','r7',1)
    call('UpdateWindow','r7')
    for focus in ['SetFocus','BringWindowToTop','SetForegroundWindow']:call(focus,'r7')
    emit(' b startup\nwndproc:')
    if services is not None:services.wndproc(shell)
    image.branch('DefWindowProcW',tail=True)
    emit('startup:')
    call('eglGetDisplay',0,check=True)
    emit(' mov r4,r0')
    call('eglInitialize','r4',cfg+8,cfg+12,check=True)
    call('eglGetConfigs','r4',0,0,cfg+4,check=True)
    call('eglChooseConfig','r4',attr,cfg,1,cfg+4,check=True)
    emit(f' ldr r5, ={cfg}\n ldr r0,[r5,#4]\n cmp r0,#0\n beq fail\n ldr r5,[r5]')
    call('eglCreateContext','r4','r5',0,0,check=True)
    emit(' mov r6,r0')
    call('eglCreateWindowSurface','r4','r5','r7',0,check=True)
    emit(' mov r5,r0')
    call('eglMakeCurrent','r4','r5','r5','r6',check=True)
    call('eglSwapIntervalNV',1)
    return msg,shell,savedRegs

def finish(image,call,shell,savedRegs,on_return=None):
    emit=image.emit
    call('eglMakeCurrent','r4',0,0,0)
    call('eglDestroySurface','r4','r5')
    call('eglDestroyContext','r4','r6')
    call('eglTerminate','r4')
    call('DestroyWindow','r7')
    emit(f'''cleanReturn:
     mov r0,#0
     b leaveCE
    fail:
     mov r0,#1
    leaveCE:
     ldr r1, ={shell}
     str r0,[r1,#20]''')
    if on_return is not None:on_return()
    emit(f''' ldr r1, ={shell}
     ldr r0,[r1,#32]
     cmp r0,#0
     beq noSDHandle''')
    call('CloseHandle','r0')
    emit(f'''noSDHandle:
     ldr r1, ={shell}
     ldr r0,[r1]
     cmp r0,#0
     beq restoreCE''')
    call('CloseHandle','r0')
    emit(f'restoreCE:\n ldr r1, ={shell}\n ldr r0,[r1,#20]\n ldr r12, ={savedRegs}')
    for j,reg in enumerate([4,5,6,7,8,9,10,11,14]):emit(f' ldr r{reg},[r12,#{4*j}]')
    emit(' add sp,sp,#32\n bx lr\n .ltorg')

def keycode():
    """r1 points to MSG. Map the two left modifiers to their legacy aliases."""
    return """ ldr r0,[r1,#8]
 cmp r0,#160
 moveq r0,#16
 cmp r0,#162
 moveq r0,#17"""

def media_event(call,emit,wide,shell):
    """Subscribe to SD removal. The handle is closed by finish()."""
    call('CreateEventW',0,0,0,wide('SDMMC_REMOVE_EVENT'))
    emit(f' ldr r1, ={shell}\n str r0,[r1,#32]')

def check_media(call,emit,shell,label,dest):
    emit(f' ldr r1, ={shell}\n ldr r0,[r1,#32]\n cmp r0,#0\n beq {label}')
    call('WaitForSingleObject','r0',0)
    emit(f' cmp r0,#0\n beq {dest}\n{label}:')

def message_pump(image,call,msg,shell,*,on_key='',quit_key=27):
    """Minimal message pump for single-scene applications.
    The key-down hook sees the normalized virtual key in r0. Branch to
    'shutdown' to exit. Reserve pump, frame, dispatch and present labels.
    """
    if not 0<=quit_key<=255:raise ValueError('invalid key')
    emit=image.emit
    emit('pump:')
    call('PeekMessageW',msg,0,0,0,1)
    emit(f""" cmp r0,#0
 beq frame
 ldr r1, ={msg}
 ldr r2,[r1,#4]
 cmp r2,#18
 beq shutdown
 cmp r2,#16
 beq shutdown
 ldr r3, ={shell}
 ldr r0,[r3,#8]
 cmp r2,r0
 beq shutdown
 ldr r0,[r3,#12]
 cmp r2,r0
 beq shutdown
 cmp r2,#256
 bne dispatch
{keycode()}
 cmp r0,#{quit_key}
 beq shutdown
{on_key}
dispatch:""")
    call('DispatchMessageW',msg)
    emit(' b pump\nframe:')
    check_media(call,emit,shell,'present','shutdown')
