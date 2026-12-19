"""One blocking dialog stack for CE notifications, SD and options.

No asset reads while waiting for a card. Audio and simulation time stop at
the outermost boundary. Inside, keep servicing the window, activity, power,
and media sensors. Dirty panels swap only after a change, never every frame.
"""
from . import wince

def emit_ui(s,*,enter='',leave='',restore=None,media=None,quitmenu='shutdown',
            levels=None,mute=None,toggles=(),credit=(),is_game=False,
            root_toggles=(),os_exit=False,render=None):
 i,e,c,p,sb=s.i,s.e,s.c,s.panel,s.s
 more=levels is not None
 if (root_toggles or os_exit) and render is None:
  raise ValueError('Custom root menu requires a render callback')
 last=2+len(root_toggles)+int(os_exit)
 # +88 stores the cursor of the parent menu, independently of alerts.
 # s+32 panel id, +36 cursor, +40 start time, +44 interrupted id,
 # +48 interrupted cursor, +60 root menu, +64 inbox generation.
 def mode(n,label='repaint21'):
  e(f' mov r0,#{n}\n b {label}')
 def jump(addr):e(' mov lr,pc\n b '+addr)
 def load_key():e(f' ldr r1, ={s.modalmsg}\n'+wince.keycode())
 def poll_sd(where,absent=''):
  tag=s.seq()
  e(f' ldr r1, ={s.shell}\n ldr r0,[r1,#32]\n cmp r0,#0\n beq sdSkip{tag}')
  c('WaitForSingleObject','r0',0)
  e(f' cmp r0,#0\n beq {where}\nsdSkip{tag}:')
 def select(n,label):e(f' cmp r9,#{n}\n beq {label}')
 def compare(n,label):e(f' cmp r0,#{n}\n beq {label}')
 def active():
  e(f''' ldr r12, ={sb}
 str r9,[r12,#32]
 str r10,[r12,#36]''')
 def choice(j,label):
  e(f' cmp r10,#{j}\n beq {label}')
 e('heartbeat21:')
 beatret=i.add(bytes(4))
 e(f' ldr r12, ={beatret}\n str lr,[r12]')
 c('GetTickCount')
 e(f''' ldr r1, ={sb}
 ldr r2,[r1,#20]
 sub r2,r0,r2
 cmp r2,#4096
 blt beatDone21
 str r0,[r1,#20]
 ldr r0,[r1,#16]
 cmp r0,#0
 beq beatDone21''')
 c('EventModify','r0',3)
 e(f'beatDone21:\n ldr r12, ={beatret}\n ldr lr,[r12]\n bx lr')
 p.routine()
 e(f'''sdModal21:
 mov r0,#3
modal21:
 ldr r12, ={s.saved}
 stmia r12,{{r8-r11,lr}}
 mov r9,r0
 mov r10,#0
 ldr r12, ={sb}
 mov r1,#0
 str r1,[r12,#44]
 str r1,[r12,#80]
 str r1,[r12,#88]
 str r9,[r12,#60]''')
 active()
 c('GetTickCount')
 e(f' ldr r1, ={sb}\n str r0,[r1,#40]')
 if callable(enter):enter()
 else:e(enter)
 select(14,'power21');select(15,'focusWait21');select(10,'readLight21')
 e(' b drawPanel21\nrepaint21:\n mov r9,r0\n mov r10,#0\n b drawPanel21')
 # Switch through the SDK broadcast, preserve all CE messages even while
 # the shell owns the screen. A missing shell cannot softlock an emulator.
 e(f'''inbox21:
 ldr r1, ={sb}
 ldr r0,[r1,#52]
 str r0,[r1,#64]
 mov r11,#1
 b shellGo21
power21:
 mov r11,#0
 ldr r1, ={sb}
 str r11,[r1,#64]
shellGo21:
 ldr r2, ={sb}
 mov r0,#0
 str r0,[r2,#56]''')
 c('glFinish')
 e(f' ldr r1, ={s.shell}\n ldr r1,[r1,#12]\n cmp r1,#0\n beq shellDone21')
 c('SendMessageW',65535,'r1','r11',0)
 e(' mov r11,#100\n b focusIdle21\nfocusWait21:\n mov r11,#0\nfocusLoop21:')
 c('PeekMessageW',s.modalmsg,0,0,0,1)
 e(f''' cmp r0,#0
 beq focusIdle21
 ldr r1, ={s.modalmsg}
 ldr r2,[r1,#4]''')
 skip=s.messages('modalExit21')
 c('DispatchMessageW',s.modalmsg)
 e(f'''{skip}:
 b focusLoop21
focusIdle21:
 ldr r1, ={sb}
 ldr r0,[r1,#12]
 cmp r0,#0
 bne modalExit21
 ldr r0,[r1,#8]
 cmp r0,#0
 bne waitMore21
 ldr r0,[r1,#56]
 cmp r0,#0
 bne focusBack21
 subs r11,r11,#1
 ble shellDone21
waitMore21:''')
 c('Sleep',10)
 e(f''' b focusLoop21
focusBack21:
 @ Input edges can be lost when another process has the focus.
 ldr r2, ={s.held}
 mov r3,#64
 mov r0,#0
clearKeys21:
 str r0,[r2],#4
 subs r3,r3,#1
 bne clearKeys21
 ldr r0,[r1,#64]
 cmp r0,#0
 beq shellDone21
 ldr r2,[r1,#52]
 cmp r0,r2
 moveq r0,#0
 streq r0,[r1,#4]
shellDone21:
 ldr r1, ={sb}
 mov r0,#0
 str r0,[r1,#64]
 cmp r9,#14
 cmpne r9,#15
 beq leaveModal21
 mov r10,#0
 b drawPanel21''')
 # Return only after a verified swap. Reinsert may be missed during sleep,
 # hence use a low-frequency file probe in addition to the SDK event.
 i.pool()
 e('panelLoop21:')
 s.beat()
 e(f''' ldr r1, ={sb}
 ldr r0,[r1,#12]
 cmp r0,#0
 bne modalExit21
 ldr r0,[r1,#8]
 cmp r0,#0
 bne focusWait21
 cmp r9,#3
 cmpne r9,#4
 beq cardWait21''')
 poll_sd('cardLost21')
 e(f''' ldr r1, ={sb}
 ldr r0,[r1]
 cmp r0,#0
 beq modalPump21
 cmp r9,#1
 bne otherAlert21
 cmp r0,#2
 beq repaint21
 b modalPump21
otherAlert21:
 cmp r9,#2
 beq modalPump21
 ldr r2,[r1,#44]
 cmp r2,#0
 beq saveModal21
 b modalPump21
cardLost21:
 @ The SD panel can interrupt a battery alert or the backlight panel.
 ldr r1, ={sb}
 ldr r2,[r1,#44]
 ldr r3,[r1,#48]
 str r2,[r1,#80]
 str r3,[r1,#84]
 mov r0,#3
saveModal21:
 ldr r1, ={sb}
 str r9,[r1,#44]
 str r10,[r1,#48]
 b repaint21
cardWait21:
 ldr r1, ={sb}
 ldr r0,[r1,#24]
 cmp r0,#0
 beq slowProbe21''')
 c('WaitForSingleObject','r0',0)
 e(' cmp r0,#0\n beq verifyCard21\nslowProbe21:')
 if media:
  c('GetTickCount')
  e(f''' ldr r1, ={sb}
 ldr r2,[r1,#68]
 sub r2,r0,r2
 cmp r2,#512
 blt modalPump21
 str r0,[r1,#68]
verifyCard21:''')
  media('modalPump21')
  e(' b popModal21')
 else:e(' b modalPump21\nverifyCard21:\n b popModal21')
 i.pool()
 e('modalPump21:')
 c('PeekMessageW',s.modalmsg,0,0,0,1)
 e(f''' cmp r0,#0
 bne modalGot21''')
 c('Sleep',16)
 e(f''' b panelLoop21
modalGot21:
 ldr r1, ={s.modalmsg}
 ldr r2,[r1,#4]''')
 skip=s.messages('modalExit21')
 e(' cmp r2,#256\n beq modalDown21\n ldr r3, =257\n cmp r2,r3\n beq modalUp21')
 c('DispatchMessageW',s.modalmsg)
 e(f''' b panelLoop21
{skip}:
 b drawPanel21
modalUp21:
{wince.keycode()}
 and r0,r0,#255
 ldr r1, ={s.held}
 mov r2,#0
 strb r2,[r1,r0]
 b panelLoop21
modalDown21:
{wince.keycode()}
 and r0,r0,#255
 ldr r1, ={s.held}
 ldrb r2,[r1,r0]
 cmp r2,#0
 bne panelLoop21
 mov r2,#1
 strb r2,[r1,r0]''')
 compare(122,'power21');compare(115,'panelLoop21')
 if more:compare(113,'muteKey21')
 compare(114,'brightness21')
 for n in (1,2):select(n,'ack21')
 select(3,'cardKey21')
 for n in (4,5,7,12):select(n,'confirm21')
 select(10,'lightKey21')
 select(9,'creditKey21')
 compare(112,'backPanel21');compare(17,'backPanel21');compare(27,'backPanel21')
 # Pause, front-end, options
 opt=[('Music',levels),('Effects',levels+4),('Mute',mute),*toggles,('Credits',None),('Back',None)] if more else [('Brightness',None),('Back',None)]
 e(f''' mov r1,#{last}
 cmp r9,#8
 moveq r1,#{len(opt)-1}
 ldr r2, ={sb}
 ldr r2,[r2,#4]
 cmp r2,#0
 beq noInboxKey21
 cmp r9,#8
 movne r1,#{last+1}
noInboxKey21:
 cmp r0,#38
 subeq r10,r10,#1
 beq wrapCursor21
 cmp r0,#40
 addeq r10,r10,#1
 beq wrapCursor21
 cmp r0,#13
 cmpne r0,#37
 cmpne r0,#39
 bne panelLoop21
 cmp r9,#8
 beq optionKey21
 ldr r2, ={sb}
 str r10,[r2,#88]''')
 for j,(_,addr) in enumerate(root_toggles,1):
  e(f''' cmp r10,#{j}
 bne skipRootToggle{j}
 ldr r2, ={addr}
 ldr r3,[r2]
 eor r3,r3,#1
 str r3,[r2]
 b drawPanel21
skipRootToggle{j}:''')
 e(f''' cmp r0,#13
 bne panelLoop21
 cmp r10,#0
 beq leaveModal21
 cmp r10,#{1+len(root_toggles)}
 moveq r0,#8
 beq repaint21''')
 if os_exit:e(' cmp r10,r1\n moveq r0,#12\n beq repaint21\n sub r1,r1,#1')
 e(''' cmp r10,r1
 bne inbox21
 cmp r9,#6
 moveq r0,#7
 movne r0,#12
 b repaint21
wrapCursor21:
 cmp r10,#0
 movlt r10,r1
 cmp r10,r1
 movgt r10,#0
 b drawPanel21
optionKey21:''')
 if more:
  for j,(_,addr) in enumerate(opt[:-2]):
   e(f' cmp r10,#{j}\n bne nextOption{j}\n ldr r1, ={addr}\n ldr r2,[r1]')
   if j<2:
    e(' cmp r0,#37\n subeq r2,r2,#1\n addne r2,r2,#1\n cmp r2,#5\n movgt r2,#5\n cmp r2,#0\n movlt r2,#0')
   else:e(' eor r2,r2,#1')
   e(' str r2,[r1]')
   if j<=2:jump('applyAudio21')
   e(f' b drawPanel21\nnextOption{j}:')
  e(f' cmp r0,#13\n bne panelLoop21\n cmp r10,#{len(opt)-2}\n moveq r0,#9\n beq repaint21\n b backPanel21\nmuteKey21:')
  jump('muteAudio21')
  e(' b drawPanel21')
 else:e(' cmp r10,#0\n beq brightness21\n b backPanel21')
 e('''creditKey21:
 cmp r0,#17
 cmpne r0,#13
 cmpne r0,#27
 bne panelLoop21
 mov r0,#8
 b repaint21
backPanel21:
 cmp r9,#8
 cmpne r9,#7
 cmpne r9,#12
 bne leaveModal21''')
 e(f''' ldr r1, ={sb}
 ldr r9,[r1,#60]
 ldr r10,[r1,#88]
 b drawPanel21
cardKey21:
 cmp r0,#17
 moveq r0,#4
 beq repaint21
 b panelLoop21
ack21:
 cmp r0,#17
 cmpne r0,#13
 bne panelLoop21
 mov r0,#0
 ldr r1, ={sb}
 str r0,[r1]
 b popModal21
confirm21:
 cmp r0,#37
 cmpne r0,#39
 eoreq r10,r10,#1
 beq drawPanel21
 cmp r0,#17
 beq noChoice21
 cmp r0,#13
 bne panelLoop21
 cmp r10,#0
 beq noChoice21
 cmp r9,#5
 beq leaveModal21
 cmp r9,#7
 beq toTitle21
 b modalExit21
noChoice21:
 cmp r9,#4
 moveq r0,#3
 beq repaint21
 cmp r9,#5
 beq modalExit21
 b backPanel21
brightness21:
 cmp r9,#10
 beq popModal21
 ldr r1, ={sb}
 ldr r2,[r1,#44]
 cmp r2,#0
 bne panelLoop21
 str r9,[r1,#44]
 str r10,[r1,#48]
 mov r9,#10
readLight21:''')
 i.pool()
 s.bl.read()
 e(' b drawPanel21\nlightKey21:\n cmp r0,#37\n bne lightRight21')
 s.bl.adjust(-1)
 e(' b drawPanel21\nlightRight21:\n cmp r0,#17\n cmpne r0,#13\n beq popModal21\n cmp r0,#39\n bne panelLoop21')
 s.bl.adjust(1)
 e(f''' b drawPanel21
popModal21:
 ldr r1, ={sb}
 ldr r9,[r1,#44]
 ldr r10,[r1,#48]
 ldr r0,[r1,#80]
 ldr r2,[r1,#84]
 str r0,[r1,#44]
 str r2,[r1,#48]
 mov r0,#0
 str r0,[r1,#80]
 cmp r9,#0
 bne drawPanel21
leaveModal21:
 mov r0,#0
 b restore21
toTitle21:
 mov r0,#1
restore21:
 ldr r1, ={sb}
 str r0,[r1,#72]
 mov r0,#0
 str r0,[r1,#32]''')
 if restore:restore()
 if callable(leave):leave()
 else:e(leave)
 c('GetTickCount')
 e(f''' ldr r1, ={sb}
 ldr r2,[r1,#40]
 sub r0,r0,r2
 ldr r3,[r1,#72]
 ldr r12, ={s.saved}
 ldmia r12,{{r8-r11,lr}}''')
 # Game reads its previous timestamp from memory after the scene pump
 # replaces r11. Move that timestamp past the entire outermost modal.
 # Preserve the zero sentinel if the menu opened before the first tick.
 if hasattr(i,'game_clock'):
  e(f''' ldr r1, ={i.game_clock}
 ldr r2,[r1]
 cmp r2,#0
 addne r2,r2,r0
 strne r2,[r1]''')
 if is_game:
  e(f' ldr r1, ={s.shell}\n ldr r1,[r1,#28]\n cmp r1,#0\n cmpne r1,#2\n addeq r11,r11,r0')
 else:e(' add r11,r11,r0')
 e(f' cmp r3,#0\n bne {quitmenu}\n bx lr')
 i.pool()
 # Dialog rendering. Rectangles, alpha atlas and strings are resident in
 # the EXE, including when a card has been pulled during the splash.
 e('drawPanel21:')
 active()
 if render is not None:
  render(s,opt,credit,root_toggles)
  p.finish()
  c('eglSwapBuffers','r4','r5')
  e(' b panelLoop21')
  i.pool()
  return
 p.begin()
 light=(239,245,251);green=(137,245,154);dim=(173,198,219);gold=(255,216,90)
 p.box(0,0,320,240,(10,24,34));p.box(15,18,290,204,(21,46,61))
 p.box(15,18,290,3,green);p.box(30,53,260,1,(61,91,104))
 p.color(green)
 titles=('','LOW BATTERY','CRITICAL BATTERY','SD CARD REMOVED','QUIT GAME?','SAVE UNAVAILABLE','PAUSED','END THIS GAME?','OPTIONS','CREDITS','BRIGHTNESS','MAIN MENU','EXIT TO GIZMONDO?')
 p.variants(tuple(t.center(30) for t in titles),sb+32,29,40)
 p.color(light)
 for n in range(1,13):select(n,'panel%d_21'%n)
 e(' b leaveModal21')
 def row(j,text,y):
  e(f' cmp r10,#{j}\n bne darkRow{row.idx}')
  p.color(gold);p.text('>',y,32)
  e(f' b rowStart{row.idx}\ndarkRow{row.idx}:')
  p.color(light)
  e(f'rowStart{row.idx}:');p.text(text,y,48)
  row.idx+=1
 row.idx=0
 def hint(text):
  p.color(dim);p.text(text,195);e(' b presentPanel21')
 for n,lines in {
  1:('Please connect the charger.','Your game is paused.'),
  2:('Connect the charger now.','The system may turn off soon.'),
  3:('Reinsert the game card','to continue playing.'),
  4:('Return to the Gizmondo Home page?',),
  5:('Cannot save to Flash Disk.','Check space and file access.','Continue without saving?'),
  7:('Return to the main menu?','Current progress will be lost.') if is_game else ('Exit to the Gizmondo Home page?',),
  12:('Return to the Gizmondo Home page?',)
 }.items():
  e(f'panel{n}_21:')
  for k,t in enumerate(lines):p.text(t,77+20*k)
  if n in [1,2]:hint('Play / Stop    Continue')
  elif n==3:hint('Stop    Quit')
  else:e(' b confirmDraw21')
 e('confirmDraw21:')
 p.color(gold)
 p.variants(('[ No ]     Yes  ','  No     [ Yes ]'),sb+36,149,96)
 hint('Left / Right    Play to confirm')
 i.pool()
 e('panel6_21:\npanel11_21:')
 row(0,'Continue',77);row(1,'Options',99)
 e(f' ldr r1, ={sb}\n ldr r0,[r1,#4]\n cmp r0,#0\n beq noMessageRow21')
 row(2,'Read message',121)
 e(' mov r11,#3\n b exitRow21\nnoMessageRow21:\n mov r11,#2\nexitRow21:\n cmp r10,r11\n bne dimExit21')
 p.color(gold);p.text('>',143,32);e(' b printExit21\ndimExit21:');p.color(light)
 e('printExit21:\n cmp r9,#6\n bne printQuit21')
 p.text('Quit to main menu' if is_game else 'Quit application',143,48);e(' b rootHint21\nprintQuit21:');p.text('Exit to Gizmondo',143,48)
 e('rootHint21:');hint('Play    Select      Stop    Back')
 e('panel8_21:')
 for j,(label,addr) in enumerate(opt):
  y=62+j*18
  row(j,label,y)
  if addr:
   values=tuple('['+'|'*n+'.'*(5-n)+']' for n in range(6)) if j<2 else (('On','Off') if label=='Vibration' else ('Off','On'))
   p.variants(values,addr,y)
 hint('Left / Right    Play    Stop')
 i.pool()
 e('panel9_21:')
 for k,t in enumerate(credit):p.text(t,73+k*19)
 hint('Stop    Back')
 e('panel10_21:')
 p.text('Display backlight',83)
 p.color(gold)
 p.variants(('[|...]','[||..]','[|||.]','[||||]'),s.bl.index,112,136)
 p.variants(('Setting unavailable','                   '),s.bl.available,146,84)
 hint('Left / Right    Stop to close')
 e('presentPanel21:')
 p.finish()
 c('eglSwapBuffers','r4','r5')
 e(' b panelLoop21')
 i.pool()
