"""Web suit (batu gunting kertas) 2 pemain online. Jalankan: python main.py"""
import os
import uuid

from nicegui import Client, app, ui

import game

# (kode room, id pemain) -> koneksi halaman yang masih hidup
connections: dict[tuple[str, str], set[str]] = {}


@ui.page('/')
def home() -> None:
    with ui.column().classes('w-full max-w-md mx-auto items-center gap-4 p-4'):
        ui.label('✊ ✋ ✌️').classes('text-6xl')
        ui.label('Suit Online').classes('text-3xl font-bold')
        ui.button('Buat room baru',
                  on_click=lambda: ui.navigate.to(f'/room/{game.new_code()}')).classes('w-full')
        ui.separator()
        code_input = ui.input('Punya kode room?').props('maxlength=6').classes('w-full')

        def join() -> None:
            code = code_input.value.strip().upper()
            if game.CODE_PATTERN.fullmatch(code):
                ui.navigate.to(f'/room/{code}')
            else:
                ui.notify('Kode harus 6 karakter yang valid', type='warning')

        code_input.on('keydown.enter', join)
        ui.button('Gabung', on_click=join).props('outline').classes('w-full')


@ui.page('/room/{code}')
async def room_page(client: Client, code: str) -> None:
    code = code.upper()
    if not game.CODE_PATTERN.fullmatch(code):
        ui.label('Kode room tidak valid.')
        ui.link('Kembali', '/')
        return

    await client.connected()
    # tersimpan per tab browser, jadi refresh halaman tetap dianggap pemain yang sama
    pid = app.storage.tab.setdefault('pid', uuid.uuid4().hex)

    room = game.join_room(code, pid)
    if room is None:
        ui.label('Room penuh (atau server sedang penuh).').classes('text-xl')
        ui.link('Buat atau pilih room lain', '/')
        return

    key = (code, pid)
    connections.setdefault(key, set()).add(client.id)

    def cleanup() -> None:
        alive = connections.get(key, set())
        alive.discard(client.id)
        if not alive:
            connections.pop(key, None)
            game.leave_room(code, pid)

    client.on_delete(cleanup)  # dipanggil setelah reconnect_timeout habis

    def pick(move: str, round_no: int) -> None:
        room.choose(pid, move, round_no)
        sync()

    @ui.refreshable
    def board() -> None:
        opponent = room.opponent(pid)
        if opponent is None:
            ui.label('Menunggu lawan…').classes('text-xl')
            ui.label('Kirim alamat halaman ini ke temanmu.')
            ui.spinner(size='lg')
            return

        ui.label(f'Kamu {room.scores[pid]}  -  {room.scores[opponent]} Lawan') \
            .classes('text-2xl font-bold')

        if room.last_result:
            mine, theirs = room.last_result[pid], room.last_result[opponent]
            text = {1: 'Kamu menang! 🎉', -1: 'Kamu kalah 😢', 0: 'Seri 🤝'}
            with ui.card().classes('w-full items-center'):
                ui.label('Hasil ronde terakhir')
                ui.label(f'{game.MOVES[mine]}  vs  {game.MOVES[theirs]}').classes('text-5xl')
                ui.label(text[game.judge(mine, theirs)]).classes('text-xl')

        chosen = room.choices.get(pid)
        if chosen:
            status = f'Kamu memilih {chosen}. Menunggu lawan…'
        elif opponent in room.choices:
            status = 'Lawan sudah memilih. Giliranmu!'
        else:
            status = 'Pilih satu'
        ui.label(status).classes('text-lg')

        with ui.row().classes('w-full justify-center gap-2'):
            for move, icon in game.MOVES.items():
                button = ui.button(
                    f'{icon} {move}',
                    on_click=lambda move=move, n=room.round_no: pick(move, n),
                ).props('no-caps size=lg')
                button.set_enabled(chosen is None)

    with ui.column().classes('w-full max-w-md mx-auto items-center gap-4 p-4'):
        ui.label(f'Room {code}').classes('text-3xl font-bold')
        board()
        ui.link('Keluar', '/')

    seen = room.version

    def sync() -> None:
        nonlocal seen
        if room.version != seen:
            seen = room.version
            board.refresh()

    ui.timer(0.3, sync)


if __name__ in {'__main__', '__mp_main__'}:
    ui.run(
        host='0.0.0.0',  # bisa diakses perangkat lain, bukan hanya localhost
        port=int(os.environ.get('PORT', 8080)),
        title='Suit Online',
        reconnect_timeout=15,  # toleransi saat HP pindah aplikasi / sinyal putus
        reload=False,
        show=False,
    )
