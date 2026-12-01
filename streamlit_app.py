"""Suit online versi Streamlit. Jalankan: streamlit run streamlit_app.py"""
import secrets
import threading
import time
import uuid

import streamlit as st

import game

TIMEOUT = 75  # detik tanpa kabar sebelum pemain dianggap keluar


@st.cache_resource
def get_store():
    """Satu objek yang dipakai bersama oleh semua pengunjung."""
    # Streamlit menjalankan tiap sesi di thread sendiri, jadi perlu lock
    return threading.Lock(), {}  # {(kode, pid): waktu terakhir terlihat}


lock, last_seen = get_store()


def prune(now: float) -> None:
    """Keluarkan pemain yang sudah lama tidak memberi kabar. Panggil di dalam lock."""
    for (code, pid), seen in list(last_seen.items()):
        if now - seen > TIMEOUT:
            del last_seen[(code, pid)]
            game.leave_room(code, pid)


def open_room(code: str) -> None:
    st.query_params['room'] = code


def leave(code: str, pid: str) -> None:
    with lock:
        last_seen.pop((code, pid), None)
        game.leave_room(code, pid)
    st.session_state.pop('robot', None)
    st.query_params.clear()


def pick(code: str, pid: str, round_no: int, move: str) -> None:
    with lock:
        room = game.rooms.get(code)
        if room:
            room.choose(pid, move, round_no)


def pick_vs_robot(move: str) -> None:
    robot = st.session_state.robot
    # robot memilih acak, tidak melihat pilihan pemain
    theirs = secrets.choice(list(game.MOVES))
    outcome = game.judge(move, theirs)
    if outcome == 1:
        robot['you'] += 1
    elif outcome == -1:
        robot['bot'] += 1
    robot['last'] = (move, theirs)
    robot['round'] += 1


def show_result(mine: str, theirs: str) -> None:
    text = {1: 'Kamu menang! 🎉', -1: 'Kamu kalah 😢', 0: 'Seri 🤝'}
    with st.container(border=True):
        st.caption('Hasil ronde terakhir')
        st.header(f'{game.MOVES[mine]}  vs  {game.MOVES[theirs]}', anchor=False)
        st.write(text[game.judge(mine, theirs)])


def move_buttons(prefix: str, on_click, args: tuple = (), disabled: bool = False) -> None:
    for column, (move, icon) in zip(st.columns(3), game.MOVES.items()):
        column.button(
            f'{icon} {move}',
            key=f'{prefix}-{move}',  # prefix berisi nomor ronde, klik basi tidak berlaku
            on_click=on_click,
            args=(*args, move),
            disabled=disabled,
            width='stretch',
        )


def robot_board() -> None:
    """Permainan sementara selama belum ada lawan. Skornya terpisah dari room."""
    robot = st.session_state.setdefault('robot', {'you': 0, 'bot': 0, 'last': None, 'round': 1})
    st.info('Menunggu lawan… Sementara itu kamu main lawan robot 🤖. '
            'Kalau teman masuk lewat alamat atau kode room ini, otomatis ganti lawan.')
    st.subheader(f"Kamu {robot['you']}  -  {robot['bot']} Robot", anchor=False)
    if robot['last']:
        show_result(*robot['last'])
    st.write('Pilih satu')
    move_buttons(f"robot-{robot['round']}", pick_vs_robot)


@st.fragment(run_every=1)
def board(code: str, pid: str) -> None:
    with lock:
        now = time.time()
        prune(now)
        room = game.join_room(code, pid)
        if room is not None:
            last_seen[(code, pid)] = now
            # salin data di dalam lock supaya tampilan konsisten
            opponent = room.opponent(pid)
            score = room.scores[pid], room.scores.get(opponent, 0)
            result = dict(room.last_result) if room.last_result else None
            chosen = room.choices.get(pid)
            opponent_ready = opponent in room.choices
            round_no = room.round_no

    if room is None:
        st.warning('Room penuh. Halaman ini mencoba lagi otomatis.')
        return
    if opponent is None:
        robot_board()
        return

    st.success('Lawanmu pemain asli.')
    st.subheader(f'Kamu {score[0]}  -  {score[1]} Lawan', anchor=False)

    if result:
        show_result(result[pid], result[opponent])

    if chosen:
        st.write(f'Kamu memilih {chosen}. Menunggu lawan…')
    elif opponent_ready:
        st.write('Lawan sudah memilih. Giliranmu!')
    else:
        st.write('Pilih satu')

    move_buttons(f'room-{round_no}', pick, (code, pid, round_no), disabled=chosen is not None)


st.set_page_config(page_title='Suit Online', page_icon='✊')
st.title('✊ ✋ ✌️ Suit Online')

pid = st.session_state.setdefault('pid', uuid.uuid4().hex)
code = st.query_params.get('room', '').upper()

if game.CODE_PATTERN.fullmatch(code):
    st.write('Kode room:')
    st.code(code, language=None)
    board(code, pid)
    st.button('Keluar', on_click=leave, args=(code, pid))
else:
    if code:
        st.error('Kode room tidak valid.')
    st.button('Buat room baru', type='primary', width='stretch',
              on_click=lambda: open_room(game.new_code()))
    st.caption('Belum ada teman? Buat room, robot menemani sampai ada yang gabung.')
    with st.form('join'):
        typed = st.text_input('Punya kode room?', max_chars=6).strip().upper()
        if st.form_submit_button('Gabung'):
            if game.CODE_PATTERN.fullmatch(typed):
                open_room(typed)
                st.rerun()
            else:
                st.error('Kode harus 6 karakter yang valid.')
