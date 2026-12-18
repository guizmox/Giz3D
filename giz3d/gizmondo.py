"""Gizmondo-specific CE services for the engine's ARM backend."""
from .ce_image import words

def vibration_driver(emit,call,add,pool,wide,device='VIB1:'):
    """One vibration device per executable. Keep its handle across scenes.

    Return the state address, startup emitter, shutdown emitter, command
    emitter. Shutdown requires unique suffixes. The command expects the
    open handle in r9. The caller owns the running flag at state+8.
    """
    motor=add(bytes(12)) # handle, number of devices, possibly running
    motorOff=add(words(0,0,0,0,0,0,0))
    motorOn=add(words(0,1,0,0,0,0,0))

    def motor_open():
     call('CreateFileW',wide(device),0xc0000000,0,0,3,0,0)
     emit(''' cmn r0,#1
 beq motorReady
 cmp r0,#0
 beq motorReady
 mov r9,r0''')
     call('DeviceIoControl','r9',0,0,0,motor+4,4,0,0)
     emit(f''' ldr r1, ={motor}
 cmp r0,#0
 ldrne r0,[r1,#4]
 cmp r0,#0
 strne r9,[r1]
 bne motorReady''')
     call('CloseHandle','r9')
     emit('motorReady:')
     pool()

    def motor_close(suffix=''):
     emit(f''' ldr r1, ={motor}
 ldr r9,[r1]
 cmp r9,#0
 beq motorClosed{suffix}
 ldr r2,[r1,#8]
 cmp r2,#0
 beq releaseMotor{suffix}''')
     call('DeviceIoControl','r9',2,motorOff,28,0,0,0,0)
     emit(f'releaseMotor{suffix}:')
     call('CloseHandle','r9')
     emit(f''' ldr r1, ={motor}
 mov r0,#0
 str r0,[r1]
motorClosed{suffix}:''')

    def trigger(on):
     call('DeviceIoControl','r9',2,motorOn if on else motorOff,28,0,0,0,0)

    return motor,motor_open,motor_close,trigger

SHELL_EVENTS=('LOWBATERY_MSG','CRITICALBATERY_MSG','SWITCHTOSHELL_MSG','SMS_MSG')

def shell_open(emit,call,add,pool,wide,mutex,duplicate,*,events=SHELL_EVENTS,reserved=0):
    """Save caller registers and register the shell messages exactly as spelled by CE.

    The caller owns control flow on duplicate-instance and API failure.
    Return register-save and state addresses. The first state word holds
    the mutex and the following words are the registered message IDs.
    """
    if not mutex or reserved<0 or reserved%4:raise ValueError('Invalid shell configuration')
    saved=add(bytes(36))
    state=add(bytes(4+4*len(events)+reserved))
    emit(f' ldr r12, ={saved}')
    for j,reg in enumerate([4,5,6,7,8,9,10,11,14]):emit(f' str r{reg},[r12,#{4*j}]')
    call('CreateMutexW',0,1,wide(mutex),check=True)
    emit(f' ldr r1, ={state}\n str r0,[r1]')
    call('GetLastError')
    emit(f' cmp r0,#183\n beq {duplicate}')
    for i,event in enumerate(events):
        call('RegisterWindowMessageW',wide(event))
        emit(f' ldr r1, ={state}\n str r0,[r1,#{4+i*4}]')
    pool()
    return saved,state
