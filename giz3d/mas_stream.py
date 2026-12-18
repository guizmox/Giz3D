"""Hardware MP3 streaming for WinCE targets with a MAS1 device.
Two buffers refilled when the driver event is set.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class Stream:
 arena: int
 offset: int
 mode: int
 loop_max: int
 file: int
 mute_slot: int=4
 block: int=32768

 def __post_init__(self):
  if self.block<2 or self.block&(self.block-1):raise ValueError("Invalid stream size")
  if self.offset<0 or self.offset%4:raise ValueError("Unaligned stream area")

def control(emit,call,mas):
 def ioctl(fn,buf=0,size=0,out=0,olen=0):
  emit(f' ldr r0, ={mas}\n ldr r0,[r0]')
  call('DeviceIoControl','r0',(29<<16)+4*fn,buf,size,out,olen,0,0)
 return ioctl

def _track(emit,cursor,reset=False):
 # A buffered stream resumes at the next byte to read, not the current
 # decoder playback position. r0 is the number of bytes returned by read().
 if cursor is None:return
 emit(f' ldr r1, ={cursor}')
 if reset:emit(' mov r2,#0')
 else:emit(' ldr r2,[r1]\n add r2,r2,r0')
 emit(' str r2,[r1]')

def open_stream(emit,call,wide,read,mas,options,cfg,ioctl,*,resume,levels=None,cursor=None):
 emit(f' cmn r0,#1\n beq openEffects\n str r0,[r8,#{cfg.file}]')
 call('CreateFileW',wide('MAS1:'),0xc0000000,0,0,3,0,0)
 emit(f''' cmn r0,#1
 beq openEffects
 ldr r10, ={mas}
 str r0,[r10]''')
 call('CreateEventW',0,0,0,0)
 emit(' str r0,[r10,#4]\n cmp r0,#0\n beq openEffects')
 if levels is None:
  emit(f''' ldr r0, ={options}
 ldr r0,[r0,#{cfg.mute_slot}]
 cmp r0,#0
 bne openEffects
 mov r0,#0
 str r0,[r10,#12]
 b primeMusic12
restartMusic12:
 mov r0,#1
 str r0,[r10,#12]
primeMusic12:''')
 else:
  from .giz_audio import MAS_GAIN,MAS_PAUSED
  # The device was just opened. Prime even a muted track so that unmute
  # requires a RESUME rather than a new read or a restart at the beginning.
  emit(f' ldr r1, ={levels+MAS_PAUSED}\n mov r0,#0\n str r0,[r1]')
  ioctl(1034,levels+MAS_GAIN,4)
 _track(emit,cursor,True)
 emit(f' ldr r0,[r8,#{cfg.file}]\n ldr r9,[r8,#{cfg.arena}]\n add r9,r9,#{cfg.offset}')
 read('r0','r9',cfg.block)
 _track(emit,cursor)
 emit(' mov r3,r0\n cmp r3,#0\n beq masPrimed12')
 ioctl(1020,'r9','r3',mas+4,4)
 emit(f' cmp r0,#0\n beq masPrimed12\n add r9,r9,#{cfg.block}\n ldr r0,[r8,#{cfg.file}]')
 read('r0','r9',cfg.block)
 _track(emit,cursor)
 emit(f' mov r3,r0\n cmp r3,#0\n beq masPrimed12')
 ioctl(1021,'r9','r3')
 emit('masPrimed12:')
 if levels is None:emit(f' ldr r0,[r10,#12]\n cmp r0,#0\n bne {resume}')
 else:emit(' mov lr,pc\n b applyAudio21')
 emit('openEffects:')

def feed(emit,call,pool,read,mas,options,cfg,ioctl,*,resume,levels=None,cursor=None,playlist=None,opener=None):
 emit('audioTick:')
 if levels is None:
  emit(f''' ldr r0, ={options}
 ldr r0,[r0,#{cfg.mute_slot}]
 cmp r0,#0
 bne {resume}''')
 else:
  from .giz_audio import MAS_PAUSED
  emit(f' ldr r0, ={levels+MAS_PAUSED}\n ldr r0,[r0]\n cmp r0,#0\n bne {resume}')
 emit(f''' ldr r10, ={mas}
 ldr r0,[r10,#4]
 cmp r0,#0
 beq {resume}''')
 call('WaitForSingleObject','r0',0)
 emit(f''' cmp r0,#0
 bne {resume}
 ldr r1,[r10,#8]
 ldr r9,[r8,#{cfg.arena}]
 add r9,r9,#{cfg.offset}
 add r9,r9,r1,lsl #{cfg.block.bit_length()-1}
 eor r1,r1,#1
 str r1,[r10,#8]
 ldr r0,[r8,#{cfg.file}]''')
 read('r0','r9',cfg.block)
 _track(emit,cursor)
 emit(f''' cmp r0,#0
 bne sendNext
 ldr r0,[r8,#{cfg.mode}]
 cmp r0,#{cfg.loop_max}
 bhi {resume}''')
 if playlist is not None:
  if opener is None or playlist.mode > cfg.loop_max:
   raise ValueError('Playlist requires an opener and a looping mode')
  playlist.advance(emit,call,cfg,opener)
 emit(f' ldr r0,[r8,#{cfg.file}]')
 call('SetFilePointer','r0',0,0,0)
 if playlist is not None:emit('masNewFile:')
 _track(emit,cursor,True)
 emit(f' ldr r0,[r8,#{cfg.file}]')
 read('r0','r9',cfg.block)
 _track(emit,cursor)
 emit(f'sendNext:\n mov r3,r0\n cmp r3,#0\n beq {resume}')
 ioctl(1021,'r9','r3')
 pool()

def toggle(emit,call,mas,options,cfg,ioctl,*,resume):
 emit(f''' ldr r1, ={options}
 ldr r0,[r1,#{cfg.mute_slot}]
 eor r0,r0,#1
 str r0,[r1,#{cfg.mute_slot}]
 cmp r0,#0
 beq restoreMusic12
 mov r9,#0
 mov lr,pc
 b uiPlay
 ldr r10, ={mas}
 ldr r0,[r10]
 cmp r0,#0
 beq {resume}''')
 ioctl(1022)
 emit(f''' b {resume}
restoreMusic12:
 ldr r10, ={mas}
 ldr r0,[r10]
 cmp r0,#0
 ldrne r0,[r10,#4]
 cmp r0,#0
 beq {resume}
 ldr r0,[r8,#{cfg.file}]
 cmp r0,#0
 beq {resume}''')
 # Restart the current track at a valid MP3 boundary, without resetting the application.
 call('SetFilePointer','r0',0,0,0)
 emit(f' mov r0,#0\n str r0,[r10,#8]\n b restartMusic12')

def close(emit,call,mas,ioctl):
 emit(f''' ldr r10, ={mas}
 ldr r0,[r10]
 cmp r0,#0
 beq noDevice''')
 ioctl(1022)
 emit(' ldr r0,[r10]')
 call('CloseHandle','r0')
 emit('noDevice:\n ldr r0,[r10,#4]\n cmp r0,#0\n beq noEvent')
 call('CloseHandle','r0')
 emit('noEvent:\n mov r0,#0\n str r0,[r10]\n str r0,[r10,#4]\n str r0,[r10,#8]')

@dataclass(frozen=True)
class Playlist:
 """Small constant array of data-file tokens, hardware stream unchanged.

 mode selects scenes where EOF advances to another track, other looping
 scenes rewind their current file. Store one-based indices in r8+previous,
 initialized to zero. name addresses a word used by the SD resume path.
 All files must have the same codec, sample rate, bitrate and layout.
 """
 tokens: int
 count: int
 previous: int
 name: int
 mode: int = 0

 def __post_init__(self):
  if not (2 <= self.count <= 255 and 0 <= self.mode <= 255):
   raise ValueError('Playlist size or mode out of range')
  if not 0 <= self.previous <= 4092 or self.previous % 4:
   raise ValueError('Unaligned or invalid track state')
  if self.tokens % 4 or self.name % 4:
   raise ValueError('Invalid token table')

 def choose(self,emit,call):
  """Return r0 = token and r1 = slot. No loop, bounded even with a fixed clock."""
  call('GetTickCount')
  # Spread the regularly spaced tick values before mapping to [0,count).
  # Exclude the last slot using a single unsigned comparison. At startup
  # previous-1 is UINT_MAX, so every slot, including 0, can be selected.
  emit(f''' ldr r2, =0x9e3779b1
 mul r3,r2,r0
 mov r3,r3,lsr #16
 ldr r1,[r8,#{self.previous}]
 mov r2,#{self.count}
 cmp r1,#0
 subne r2,r2,#1
 mul r0,r2,r3
 mov r0,r0,lsr #16
 sub r1,r1,#1
 cmp r0,r1
 addhs r0,r0,#1
 add r1,r0,#1
 ldr r2, ={self.tokens}
 ldr r0,[r2,r0,lsl #2]''')

 def advance(self,emit,call,cfg,opener):
  """Open next file before closing old. Keep current on failure.

  Entry r0 = scene. opener('r0') must preserve r8-r11, return the opened
  file or INVALID_HANDLE_VALUE. r9 holds an active decoder refill buffer.
  """
  emit(f' cmp r0,#{self.mode}\n bne masRewind')
  self.choose(emit,call)
  emit(' mov r10,r1')
  opener('r0')
  emit(f''' cmn r0,#1
 beq masRewind
 cmp r0,#0
 beq masRewind
 ldr r1,[r8,#{cfg.file}]
 str r0,[r8,#{cfg.file}]
 str r10,[r8,#{self.previous}]
 sub r10,r10,#1
 ldr r2, ={self.tokens}
 ldr r2,[r2,r10,lsl #2]
 ldr r3, ={self.name}
 str r2,[r3]
 mov r0,r1''')
  call('CloseHandle','r0')
  emit(' b masNewFile\nmasRewind:')
