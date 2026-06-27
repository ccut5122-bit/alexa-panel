import os,json,time,base64,hashlib,secrets,logging,urllib.request,urllib.error,sys,urllib.parse

logging.basicConfig(format='%(asctime)s - %(message)s',level=logging.INFO)
log=logging.getLogger('bot')

BOT_TOKEN='8827841865:AAGg0rR58yLvsN32Ach7vHq0t6y6Mw9dVv0'
MAIN_ADMIN=8295208785
FIREBASE_URL='https://sb-rex-11-default-rtdb.asia-southeast1.firebasedatabase.app'
ENC_KEY='laguna@2026#asia!protect'
API_BASE=f'https://api.telegram.org/bot{BOT_TOKEN}'

# --- Telegram API helpers ---
def tg_call(method,data=None):
    url=f'{API_BASE}/{method}'
    if data:
        req=urllib.request.Request(url,data=urllib.parse.urlencode(data).encode())
        req.add_header('Content-Type','application/x-www-form-urlencoded')
    else:
        req=urllib.request.Request(url)
    try:
        r=urllib.request.urlopen(req,timeout=30)
        return json.loads(r.read())
    except urllib.error.HTTPError as e:
        log.error(f'TG HTTP {e.code}: {e.read().decode()[:200]}')
        return None
    except Exception as e:
        log.error(f'TG error: {e}')
        return None

def tg_send(chat_id,text,parse_mode='',reply_markup=None):
    d={'chat_id':chat_id,'text':text}
    if parse_mode:d['parse_mode']=parse_mode
    if reply_markup:d['reply_markup']=json.dumps(reply_markup)
    return tg_call('sendMessage',d)

def tg_edit(chat_id,msg_id,text,parse_mode='',reply_markup=None):
    d={'chat_id':chat_id,'message_id':msg_id,'text':text}
    if parse_mode:d['parse_mode']=parse_mode
    if reply_markup:d['reply_markup']=json.dumps(reply_markup)
    return tg_call('editMessageText',d)

def tg_answer_cb(cb_id,text='',alert=False):
    d={'callback_query_id':cb_id,'text':text,'show_alert':alert}
    return tg_call('answerCallbackQuery',d)

def tg_delete(chat_id,msg_id):
    return tg_call('deleteMessage',{'chat_id':chat_id,'message_id':msg_id})

def tg_send_inline(chat_id,text,parse_mode='',reply_markup=None):
    return tg_send(chat_id,text,parse_mode,reply_markup)

# --- Inline Keyboard builders ---
def btn(text,callback_data):
    return {'text':text,'callback_data':callback_data}

def row(*btns):
    return list(btns)

def main_menu_keyboard(is_admin_user,is_main):
    kb=[]
    kb.append(row(btn('🔑 Set Password','setpass'),btn('🗑 Delete Password','delpass')))
    if is_main:
        kb.append(row(btn('➕ Add Admin','addadmin'),btn('❌ Remove Admin','rmadmin')))
    kb.append(row(btn('📋 List Passwords','listpass'),btn('👥 Admins','listadmins')))
    if is_main:
        kb.append(row(btn('👤 My ID','myid')))
    return {'inline_keyboard':kb}

# --- Crypto & Firebase ---
def xor_encrypt(text):
    k=ENC_KEY.encode();data=text.encode()
    return base64.b64encode(bytes(data[i]^k[i%len(k)] for i in range(len(data)))).decode()

def xor_decrypt(enc):
    k=ENC_KEY.encode();data=base64.b64decode(enc.encode())
    return bytes(data[i]^k[i%len(k)] for i in range(len(data))).decode()

def fb_put(path,data):
    j=json.dumps(data).encode()
    r=urllib.request.Request(f'{FIREBASE_URL}/{path}.json',data=j,method='PUT')
    r.add_header('Content-Type','application/json')
    return json.loads(urllib.request.urlopen(r,timeout=15).read())

def fb_get(path):
    try:
        r=urllib.request.urlopen(f'{FIREBASE_URL}/{path}.json',timeout=10)
        return json.loads(r.read())
    except: return None

def fb_delete(path):
    r=urllib.request.Request(f'{FIREBASE_URL}/{path}.json',method='DELETE')
    return json.loads(urllib.request.urlopen(r,timeout=15).read())

def hash_pass(p):
    return hashlib.sha256(p.encode()).hexdigest()[:16]

def is_sub_admin(uid):
    ad=fb_get('asia_protection/admins')
    return ad and str(uid) in ad

def is_admin(uid):
    return uid==MAIN_ADMIN or is_sub_admin(uid)

# --- User state for multi-step actions ---
user_state={}

# --- Command Handlers ---
def cmd_start(chat_id,uid):
    if not is_admin(uid):
        tg_send(chat_id,'⛔ *ACCESS DENIED*\n\nYou are not authorized to use this bot.',parse_mode='Markdown')
        return
    is_main=(uid==MAIN_ADMIN)
    tg_send(chat_id,
        '🏆 *ALEXA PASSWORD* 🏆\n\n'
        'Premium Panel Management\n'
        'Use the buttons below to control your panel.\n\n'
        '_All data is encrypted & secure._',
        parse_mode='Markdown',
        reply_markup=main_menu_keyboard(True,is_main))

def cmd_myid(chat_id,uid):
    tg_send(chat_id,f'👤 *Your Telegram ID:* `{uid}`',parse_mode='Markdown')

def cmd_setpass(chat_id,uid):
    if not is_admin(uid):
        tg_send(chat_id,'⛔ Access Denied')
        return
    user_state[uid]={'action':'awaiting_pass','is_main':uid==MAIN_ADMIN}
    tg_send(chat_id,'🔑 *Set New Password*\n\nPlease enter the password you want to set (4-20 chars):',parse_mode='Markdown',
        reply_markup={'inline_keyboard':[[btn('❌ Cancel','cancel')]]})

def cmd_delpass(chat_id,uid):
    if uid!=MAIN_ADMIN:
        tg_send(chat_id,'⛔ Only main admin can delete passwords')
        return
    user_state[uid]={'action':'awaiting_delpass','is_main':True}
    tg_send(chat_id,'🗑 *Delete Password*\n\nPlease enter the password to delete:',parse_mode='Markdown',
        reply_markup={'inline_keyboard':[[btn('❌ Cancel','cancel')]]})

def cmd_listpass(chat_id,uid):
    if not is_admin(uid):
        tg_send(chat_id,'⛔ Access Denied')
        return
    pwds=fb_get('asia_protection/passwords')
    if not pwds:
        tg_send(chat_id,'📭 *No passwords set.*\n\nUse /setpass to create one.',parse_mode='Markdown',
            reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})
        return
    msg='📋 *Panel Passwords*\n\n'
    for pid,data in pwds.items():
        try: p=xor_decrypt(data.get('p',''))
        except: p='???'
        active='✅ Active' if data.get('a')!='0' else '❌ Inactive'
        browser='🔒 Yes' if data.get('b') else '🔓 No'
        last=data.get('l','Never')
        if last!='Never':
            try:
                mins=int((time.time()-int(last))/60)
                if mins<60: last=f'{mins}m ago'
                else: last=f'{mins//60}h {mins%60}m ago'
            except: pass
        created_by='👑 Admin' if data.get('a')=='1' else '👤 Sub-Admin'
        msg+=f'`{p}`\n  Status: {active} | Browser: {browser}\n  Last Login: {last}\n\n'
    if len(msg)>4000:
        for i in range(0,len(msg),4000):
            tg_send(chat_id,msg[i:i+4000],parse_mode='Markdown')
    else:
        tg_send(chat_id,msg,parse_mode='Markdown',
            reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})

def cmd_addadmin(chat_id,uid):
    if uid!=MAIN_ADMIN:
        tg_send(chat_id,'⛔ Only main admin can add sub-admins')
        return
    user_state[uid]={'action':'awaiting_addadmin','is_main':True}
    tg_send(chat_id,'➕ *Add Sub-Admin*\n\nSend the Telegram ID of the user to add as sub-admin:',parse_mode='Markdown',
        reply_markup={'inline_keyboard':[[btn('❌ Cancel','cancel')]]})

def cmd_rmadmin(chat_id,uid):
    if uid!=MAIN_ADMIN:
        tg_send(chat_id,'⛔ Only main admin can remove sub-admins')
        return
    existing=fb_get('asia_protection/admins') or {}
    if not existing:
        tg_send(chat_id,'📭 *No sub-admins to remove.*',parse_mode='Markdown',
            reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})
        return
    kb=[[btn(f'❌ {aid}','rmadmin_'+aid)] for aid in existing]
    kb.append([btn('🔙 Back','menu')])
    tg_send(chat_id,'🗑 *Remove Sub-Admin*\n\nSelect a sub-admin to remove:',parse_mode='Markdown',
        reply_markup={'inline_keyboard':kb})

def cmd_listadmins(chat_id,uid):
    if uid!=MAIN_ADMIN:
        tg_send(chat_id,'⛔ Only main admin can view sub-admins')
        return
    existing=fb_get('asia_protection/admins') or {}
    msg='👥 *Sub-Admins*\n\n'
    if not existing:
        msg+='No sub-admins added yet.'
    else:
        for aid,ts in existing.items():
            msg+=f'• `{aid}` (added {ts})\n'
    tg_send(chat_id,msg,parse_mode='Markdown',
        reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})

# --- Callback Query Handler ---
def handle_callback(cb):
    cb_id=cb['id']
    data=cb['data']
    chat_id=cb['message']['chat']['id']
    msg_id=cb['message']['message_id']
    uid=cb['from']['id']

    if data=='menu':
        tg_delete(chat_id,msg_id)
        cmd_start(chat_id,uid)
        tg_answer_cb(cb_id)

    elif data=='cancel':
        if uid in user_state: del user_state[uid]
        tg_delete(chat_id,msg_id)
        tg_answer_cb(cb_id,'Cancelled')
        cmd_start(chat_id,uid)

    elif data=='setpass':
        tg_answer_cb(cb_id)
        tg_delete(chat_id,msg_id)
        cmd_setpass(chat_id,uid)

    elif data=='delpass':
        tg_answer_cb(cb_id)
        tg_delete(chat_id,msg_id)
        cmd_delpass(chat_id,uid)

    elif data=='listpass':
        tg_answer_cb(cb_id)
        tg_delete(chat_id,msg_id)
        cmd_listpass(chat_id,uid)

    elif data=='listadmins':
        tg_answer_cb(cb_id)
        tg_delete(chat_id,msg_id)
        cmd_listadmins(chat_id,uid)

    elif data=='addadmin':
        tg_answer_cb(cb_id)
        tg_delete(chat_id,msg_id)
        cmd_addadmin(chat_id,uid)

    elif data=='myid':
        tg_answer_cb(cb_id,f'Your ID: {uid}')

    elif data.startswith('rmadmin_'):
        if uid!=MAIN_ADMIN:
            tg_answer_cb(cb_id,'Access Denied',alert=True)
            return
        aid=data.split('_',1)[1]
        existing=fb_get('asia_protection/admins') or {}
        if aid in existing:
            del existing[aid]
            fb_put('asia_protection/admins',existing)
            tg_answer_cb(cb_id,'✅ Removed!')
            tg_delete(chat_id,msg_id)
            cmd_listadmins(chat_id,uid)
        else:
            tg_answer_cb(cb_id,'Not found',alert=True)

    else:
        tg_answer_cb(cb_id)

# --- Text Message Handler ---
def handle_msg(msg):
    if 'text' not in msg: return
    chat_id=msg['chat']['id']
    uid=msg['from']['id']
    text=msg['text'].strip()
    parts=text.split()
    cmd=parts[0].lower()

    # Check for user state (multi-step)
    if uid in user_state:
        state=user_state[uid]
        action=state.get('action')

        if action=='awaiting_pass':
            if text==cmd or text.startswith('/'): return
            if len(text)<4 or len(text)>20:
                tg_send(chat_id,'❌ Password must be 4-20 chars. Try again:',
                    reply_markup={'inline_keyboard':[[btn('❌ Cancel','cancel')]]})
                return
            pid=hash_pass(text)
            now=int(time.time())
            entry={
                'p':xor_encrypt(text),
                'b':'','a':'1' if uid==MAIN_ADMIN else '0',
                't':str(now),'l':'','u':str(uid)
            }
            fb_put(f'asia_protection/passwords/{pid}',entry)
            del user_state[uid]
            tg_send(chat_id,f'✅ *Password SET!*\n\n`{text}`\nHash: `{pid}`',parse_mode='Markdown',
                reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})
            return

        elif action=='awaiting_delpass':
            if uid!=MAIN_ADMIN:
                del user_state[uid]; return
            if text==cmd or text.startswith('/'): return
            pid=hash_pass(text)
            fb_delete(f'asia_protection/passwords/{pid}')
            del user_state[uid]
            tg_send(chat_id,f'🗑 *Password DELETED:* `{text}`',parse_mode='Markdown',
                reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})
            return

        elif action=='awaiting_addadmin':
            if uid!=MAIN_ADMIN: del user_state[uid]; return
            if text==cmd or text.startswith('/'): return
            try:
                aid=str(int(text.strip()))
            except:
                tg_send(chat_id,'❌ Invalid ID. Must be numeric. Try again:',
                    reply_markup={'inline_keyboard':[[btn('❌ Cancel','cancel')]]})
                return
            existing=fb_get('asia_protection/admins') or {}
            existing[aid]=str(int(time.time()))
            fb_put('asia_protection/admins',existing)
            del user_state[uid]
            tg_send(chat_id,f'✅ *Sub-Admin ADDED:* `{aid}`',parse_mode='Markdown',
                reply_markup={'inline_keyboard':[[btn('🔙 Back','menu')]]})
            return

        # Cancel on any command
        if text.startswith('/') or text.lower()=='cancel':
            del user_state[uid]
            tg_send(chat_id,'❌ Cancelled.')
            cmd_start(chat_id,uid)
            return

    # Regular commands
    if cmd=='/start':
        cmd_start(chat_id,uid)
    elif cmd=='/myid':
        cmd_myid(chat_id,uid)
    elif cmd=='/setpass':
        cmd_setpass(chat_id,uid)
    elif cmd=='/delpass':
        cmd_delpass(chat_id,uid)
    elif cmd=='/passwords' or cmd=='/list':
        cmd_listpass(chat_id,uid)
    elif cmd=='/addadmin':
        cmd_addadmin(chat_id,uid)
    elif cmd=='/rmadmin':
        cmd_rmadmin(chat_id,uid)
    elif cmd=='/admins' or cmd=='/adminlist':
        cmd_listadmins(chat_id,uid)
    elif cmd=='/menu':
        cmd_start(chat_id,uid)
    elif not text.startswith('/'):
        # If not in state, show menu
        if is_admin(uid):
            cmd_start(chat_id,uid)

def set_commands():
    cmds=[
        {'command':'start','description':'🏠 Main Menu'},
        {'command':'setpass','description':'🔑 Set a new password'},
        {'command':'delpass','description':'🗑 Delete a password'},
        {'command':'passwords','description':'📋 List all passwords'},
        {'command':'addadmin','description':'➕ Add sub-admin'},
        {'command':'rmadmin','description':'❌ Remove sub-admin'},
        {'command':'admins','description':'👥 List sub-admins'},
        {'command':'myid','description':'👤 Your Telegram ID'},
    ]
    tg_call('setMyCommands',{'commands':json.dumps(cmds)})
    log.info('Bot commands set')

def main():
    log.info('Bot started (premium mode)')
    set_commands()
    offset=0
    while True:
        try:
            url=f'{API_BASE}/getUpdates?timeout=30&offset={offset}'
            r=urllib.request.urlopen(url,timeout=35)
            data=json.loads(r.read())
            if data.get('ok') and data.get('result'):
                for update in data['result']:
                    offset=update['update_id']+1
                    if 'callback_query' in update:
                        handle_callback(update['callback_query'])
                    elif 'message' in update:
                        handle_msg(update['message'])
        except urllib.error.HTTPError as e:
            log.error(f'HTTP {e.code}')
            time.sleep(5)
        except Exception as e:
            log.error(f'Error: {e}')
            time.sleep(5)

if __name__=='__main__':
    main()
