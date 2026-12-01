"""Suit online versi Streamlit. Jalankan: streamlit run streamlit_app.py"""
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
    st.query_params.clear()


def pick(code: str, pid: str, move: str, round_no: int) -> None:
    with lock:
        room = game.rooms.get(code)
        if room:
            room.choose(pid, move, round_no)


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
        st.info('Menunggu lawan… Kirim alamat halaman ini atau kode room ke temanmu.')
        return

    st.subheader(f'Kamu {score[0]}  -  {score[1]} Lawan')

    if result:
        mine, theirs = result[pid], result[opponent]
        text = {1: 'Kamu menang! 🎉', -1: 'Kamu kalah 😢', 0: 'Seri 🤝'}
        with st.container(border=True):
            st.caption('Hasil ronde terakhir')
            st.header(f'{game.MOVES[mine]}  vs  {game.MOVES[theirs]}')
            st.write(text[game.judge(mine, theirs)])

    if chosen:
        st.write(f'Kamu memilih {chosen}. Menunggu lawan…')
    elif opponent_ready:
        st.write('Lawan sudah memilih. Giliranmu!')
    else:
        st.write('Pilih satu')

    for column, (move, icon) in zip(st.columns(3), game.MOVES.items()):
        column.button(
            f'{icon} {move}',
            key=f'{move}-{round_no}',  # klik dari ronde lama otomatis tidak berlaku
            on_click=pick,
            args=(code, pid, move, round_no),
            disabled=chosen is not None,
            width='stretch',
        )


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
    with st.form('join'):
        typed = st.text_input('Punya kode room?', max_chars=6).strip().upper()
        if st.form_submit_button('Gabung'):
            if game.CODE_PATTERN.fullmatch(typed):
                open_room(typed)
                st.rerun()
            else:
                st.error('Kode harus 6 karakter yang valid.')
