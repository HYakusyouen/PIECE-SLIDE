from urllib.parse import quote
from pyscript import document, when, fetch
import copy
import math
import random

# =========================
# 画面の取得
# =========================
canvas = document.getElementById("game_canvas")
ctx = canvas.getContext("2d")

# 完成図用Canvas
answer_canvas = document.getElementById(
    "answer_canvas"
)

answer_ctx = answer_canvas.getContext("2d")


# =========================
# 碁盤の設定
# =========================
COLS = 4
ROWS = 4
CELL = 100

WIDTH = COLS * CELL
HEIGHT = ROWS * CELL

# =========================
# ゲームデータ
# =========================
board = []
pieces = []
answer_board = []

grid_visible = True
grid_color = "#000000"
grid_width = 1

image_cache = {}

# 選択中のピース
selected_piece = None

game_over = False

initial_pieces = []

current_map_filename = ""

# =========================
# 回転レベル設定
# =========================
LEVEL = 0

ROTATE_SETTING = {
    0: {"rate": 0.0, "angles": []},
    1: {"rate": 0.2, "angles": [90]},
    2: {"rate": 0.4, "angles": [90, 180]},
    3: {"rate": 0.6, "angles": [90, 180, 270]},
}

# =========================
# ヒント設定
# =========================
hint_level = 0

hint_piece = None

hint_cell = None


# =========================
# 画像読み込み
# =========================
async def load_image(path):
    
    if path in image_cache:
        return image_cache[path]

    img = document.createElement("img")

    img.src = quote(path, safe="/")

    try:

        await img.decode()

        image_cache[path] = img

        return img

    except Exception:

        print("画像が見つかりません:", path)

        return None


# =========================
# 碁盤の描画
# =========================
def draw_board():

    ctx.fillStyle = "#505050"

    ctx.fillRect(0, 0, WIDTH, HEIGHT)

    if board:

        for y in range(ROWS):

            for x in range(COLS):

                tile = board[y][x]

                if tile and tile.get("image_name"):

                    folder = tile.get("folder", "")
                    name = tile["image_name"]

                    path = f"images/{folder}/{name}"

                    img = image_cache.get(path)

                    if img is not None:

                        ctx.drawImage(
                            img,
                            x * CELL,
                            y * CELL,
                            CELL,
                            CELL
                        )
# =========================
# ピースの描画
# =========================
def draw_pieces():

    # 駒サイズをセルの80％にする
    size = int(CELL * 0.8)

    # セルの中央に配置するための余白
    offset = (CELL - size) / 2

    for p in pieces:

        folder = p["folder"]
        name = p["image_name"]

        path = f"player/{folder}/{name}"

        img = image_cache.get(path)

        if img is not None:

            x = p["x"] * CELL + offset
            y = p["y"] * CELL + offset

            ctx.drawImage(
                img,
                x,
                y,
                size,
                size
            )



# =========================
# 格子線の描画
# =========================
def draw_grid():

    if not grid_visible:
        return

    ctx.strokeStyle = grid_color
    ctx.lineWidth = grid_width

    for y in range(ROWS):

        for x in range(COLS):

            ctx.strokeRect(
                x * CELL,
                y * CELL,
                CELL,
                CELL
            )

def draw_game():

    draw_board()
    draw_pieces()
    draw_grid()
    draw_selected_piece()
    draw_hint_piece()

    # 完成図の描画
    if answer_board and hint_level >= 1:
        draw_answer_board()



# =========================
# クリア判定
# =========================
def check_win():

    if not answer_board:
        return False

    # 完成図のサイズ確認
    if len(answer_board) != ROWS:
        return False

    if any(len(row) != COLS for row in answer_board):
        return False

    has_answer = False

    for y in range(ROWS):

        for x in range(COLS):

            answer = answer_board[y][x]

            # 完成図にピースがないマス
            if not answer:
                continue

            has_answer = True

            piece = get_piece_at(x, y)

            # ピースが存在しない
            if piece is None:
                return False

            # フォルダの比較
            if piece["folder"] != answer["folder"]:
                return False

            # 画像名の比較
            if piece["image_name"] != answer["image_name"]:
                return False

    return has_answer


# =========================
# 自己ベストの保存
# =========================
def save_best_moves():

    from js import window

    # 問題別・移動方式別の保存名
    key = (
        f"PIECE_SLIDE:"
        f"{current_map_filename}:"
        f"{MOVE_MODE}"
    )

    try:

        storage = window.localStorage

        saved = storage.getItem(key)

        try:
            best = int(saved)
        except (TypeError, ValueError):
            best = move_count

        # 自己ベスト更新
        if move_count < best:
            best = move_count

        storage.setItem(key, str(best))

        return best

    except Exception as e:

        print("自己ベスト保存エラー:", e)

        return None

# =========================
# クリアポップアップ
# =========================
def show_win_popup():

    best = save_best_moves()

    document.getElementById(
        "win_moves"
    ).textContent = f"今回の手数：{move_count}手"

    if best is None:

        best_message = "自己ベスト：保存できません"

    else:

        best_message = f"自己ベスト：{best}手"

    document.getElementById(
        "win_best"
    ).textContent = best_message

    document.getElementById(
        "win_popup"
    ).showModal()


# =========================
# クリアポップアップを閉じる
# =========================
@when("click", "#win_close_button")
def close_win_popup(event):

    document.getElementById(
        "win_popup"
    ).close()



# =========================
# 碁盤クリック・タップ処理
# =========================
@when("click", "#game_canvas")
def handle_click(event):
    global selected_piece
    global game_over
    global move_count


    if game_over:
        return

    rect = canvas.getBoundingClientRect()

    if rect.width <= 0 or rect.height <= 0:
        return

    # スマートフォンの表示倍率にも対応
    mx = (event.clientX - rect.left) * canvas.width / rect.width
    my = (event.clientY - rect.top) * canvas.height / rect.height

    gx = int(mx // CELL)
    gy = int(my // CELL)

    # 盤面範囲の確認
    if not (0 <= gx < COLS and 0 <= gy < ROWS):
        return

    target = get_piece_at(gx, gy)

    message = document.getElementById(
        "game_message"
    )

    # =========================
    # 1回目：ピース選択
    # =========================
    if selected_piece is None:

        if target is not None:

            selected_piece = target

            message.textContent = "移動先を選択してください"

    # =========================
    # 同じピースなら選択解除
    # =========================
    elif target is selected_piece:

        selected_piece = None

        message.textContent = "選択を解除しました"

    # =========================
    # 別のピースを選択
    # =========================
    elif target is not None:

        selected_piece = target

        message.textContent = "移動先を選択してください"

    # =========================
    # 空きマスへのスライド移動
    # =========================
    else:

        if can_move_to(selected_piece, gx, gy):

            # ピースの移動

            selected_piece["x"] = gx
            selected_piece["y"] = gy

            # 移動手数を加算
            move_count += 1
            update_move_count()

            selected_piece = None

            message.textContent = "次のピースを選択してください"

            # 正解判定
            if check_win():

                game_over = True

                message.textContent = "クリア！"

        else:

            message.textContent = "そのマスには移動できません"

    draw_game()

    if game_over:

        show_win_popup()


# =========================
# 問題読込
# =========================
async def load_map(event):
    global selected_piece
    global COLS, ROWS, CELL
    global WIDTH, HEIGHT
    global board, pieces, answer_board
    global grid_visible, grid_color, grid_width
    global game_over
    global initial_pieces
    global hint_level, hint_piece, hint_cell
    global MOVE_MODE
    global move_count   
    global current_map_filename


    message = document.getElementById(
        "game_message"
    )

    filename = document.getElementById(
        "map_select"
    ).value

    if not filename:

        message.textContent = "問題を選択してください"

        return

    try:

        response = await fetch(
            "maps/" + quote(filename, safe=""),
            cache="no-store"
        )

        if not response.ok:

            raise Exception("問題が見つかりません")

        data = await response.json()

        COLS = data["cols"]
        ROWS = data["rows"]
        CELL = data["cell"]

        # 移動方式の読み込み
        MOVE_MODE = data.get("move_mode", "one")

        update_move_buttons()


        board = data["board"]
        pieces = data["pieces"]

    
        for p in pieces:
            p["angle"] = 0


        # 初期状態を保存
        initial_pieces = copy.deepcopy(pieces)   

        selected_piece = None
        game_over = False

        move_count = 0
        current_map_filename = ""
        update_move_count()

        answer_board = data["answer_board"]

        grid_visible = data.get("grid_visible", True)

        r, g, b = data.get("grid_color", [0, 0, 0])

        grid_color = f"rgb({r},{g},{b})"

        grid_width = data.get("grid_width", 1)

        # 碁盤サイズ変更
        WIDTH = COLS * CELL
        HEIGHT = ROWS * CELL

        canvas.width = WIDTH
        canvas.height = HEIGHT

        # タイル画像読み込み
        for row in board:

            for tile in row:

                if tile and tile.get("image_name"):

                    folder = tile.get("folder", "")
                    name = tile["image_name"]

                    await load_image(
                        f"images/{folder}/{name}"
                    )

        # ピース画像読み込み
        for p in pieces:

            folder = p["folder"]
            name = p["image_name"]

            await load_image(
                f"player/{folder}/{name}"
            )

        # 完成図の画像読み込み
        for row in answer_board:

            for p in row:

                if p:

                    folder = p["folder"]
                    name = p["image_name"]

                    await load_image(
                        f"player/{folder}/{name}"
                    )

        # 問題読込時に完成図を表示
        document.getElementById(
            "answer_area"
        ).hidden = False

        hint_level = 1
        hint_piece = None
        hint_cell = None

        draw_answer_board()

        current_map_filename = filename

        draw_game()

        message.textContent = "問題読込完了"

    except Exception as e:

        message.textContent = f"読込エラー：{e}"

# =========================
# 問題選択確認ポップアップ
# =========================
@when("change", "#map_select")
def select_map(event):

    filename = document.getElementById(
        "map_select"
    ).value

    if not filename:
        return

    document.getElementById(
        "selected_map_name"
    ).textContent = filename.removesuffix(".json")

    document.getElementById(
        "map_confirm_popup"
    ).showModal()


# =========================
# 問題開始ボタン
# =========================
@when("click", "#map_start_button")
async def start_selected_map(event):

    document.getElementById(
        "map_confirm_popup"
    ).close()

    select = document.getElementById(
        "map_select"
    )

    select.disabled = True

    try:
        await load_map(event)

    finally:
        select.disabled = False


# =========================
# 問題選択キャンセル
# =========================
@when("click", "#map_cancel_button")
def cancel_selected_map(event):

    document.getElementById(
        "map_select"
    ).value = current_map_filename

    document.getElementById(
        "map_confirm_popup"
    ).close()


# =========================
# ESCキーによるキャンセル
# =========================
@when("cancel", "#map_confirm_popup")
def cancel_map_escape(event):

    event.preventDefault()

    cancel_selected_map(event)


# =========================
# 問題一覧の読み込み
# =========================
async def load_map_list():
 
    response = await fetch(
        "maps/map_list.json",
        cache="no-store"
    )

    if not response.ok:

        document.getElementById(
            "game_message"
        ).textContent = "問題一覧が見つかりません"

        return

    files = await response.json()

    select = document.getElementById(
        "map_select"
    )

    select.textContent = ""

    # 最初に「問題を選択」を表示
    option = document.createElement("option")
    option.value = ""
    option.textContent = "問題を選択"

    select.appendChild(option)

    for filename in files:

        option = document.createElement("option")

        option.value = filename

        option.textContent = filename.removesuffix(
            ".json"
        )

        select.appendChild(option)

# =========================
# 指定座標のピース取得
# =========================
def get_piece_at(x, y):

    for p in pieces:

        if p["x"] == x and p["y"] == y:

            return p

    return None


# =========================
# スライド移動可能判定
# =========================
MOVE_MODE = "one"

move_count = 0

def can_move_to(piece, nx, ny):

    x = piece["x"]
    y = piece["y"]

    dx = nx - x
    dy = ny - y

    # 盤面の範囲外は禁止
    if not (0 <= nx < COLS and 0 <= ny < ROWS):
        return False

    # 同じ場所は禁止
    if dx == 0 and dy == 0:
        return False

    # 斜め移動は禁止
    if dx != 0 and dy != 0:
        return False

    # 1コマずつの場合
    if MOVE_MODE == "one":

        if abs(dx) + abs(dy) != 1:
            return False

    # 移動する方向
    step_x = (dx > 0) - (dx < 0)
    step_y = (dy > 0) - (dy < 0)

    cx = x + step_x
    cy = y + step_y

    # 移動経路の確認
    while True:

        tile = board[cy][cx]

        # 通行できないマス
        if tile.get("walk", 1) == 0:
            return False

        # 他のピースが存在するマス
        if get_piece_at(cx, cy) is not None:
            return False

        # 移動先に到達
        if cx == nx and cy == ny:
            return True

        cx += step_x
        cy += step_y

# =========================
# 移動手数の表示
# =========================
def update_move_count():

    document.getElementById(
        "move_count"
    ).textContent = f"移動手数：{move_count}手"


# =========================
# 選択した駒の黄色枠
# =========================
def draw_selected_piece():

    if selected_piece is None:
        return

    # 駒サイズ
    size = int(CELL * 0.8)

    # セルの中央に配置
    offset = (CELL - size) / 2

    x = selected_piece["x"] * CELL + offset
    y = selected_piece["y"] * CELL + offset

    # 黄色枠
    ctx.strokeStyle = "#ffff00"
    ctx.lineWidth = 5

    ctx.strokeRect(
        x,
        y,
        size,
        size
    )


# =========================
# リスタート
# =========================
@when("click", "#reset_button")
def restart_game(event):
    global hint_piece, hint_cell
    global pieces
    global selected_piece
    global game_over
    global move_count

    if not initial_pieces:
        return

    pieces = copy.deepcopy(initial_pieces)

    hint_piece = None
    hint_cell = None

    if hint_level >= 1:
        draw_answer_board()    

    selected_piece = None

    game_over = False

    move_count = 0
    update_move_count()   

    document.getElementById(
        "game_message"
    ).textContent = "最初からスタート"

    draw_game()

# =========================
# 移動方式変更
# =========================
def change_move_mode(mode):

    global MOVE_MODE

    if MOVE_MODE == mode:
        return

    MOVE_MODE = mode

    # 初期配置に戻す
    restart_game(None)

    update_move_buttons()

    label = (
        "1コマずつ"
        if MOVE_MODE == "one"
        else "ちょくせん"
    )

    document.getElementById(
        "game_message"
    ).textContent = f"{label}に変更しました"


# =========================
# 1コマずつボタン
# =========================
@when("click", "#move_one_button")
def select_move_one(event):

    change_move_mode("one")


# =========================
# ちょくせんボタン
# =========================
@when("click", "#move_straight_button")
def select_move_straight(event):

    change_move_mode("straight")

# =========================
# 完成図の描画
# =========================
def draw_answer_board():

    if not answer_board:
        return

 # 確認用
    document.getElementById(
        "answer_area"
    ).querySelector("p").textContent = "完成図"



    answer_canvas.width = COLS * CELL
    answer_canvas.height = ROWS * CELL

    answer_ctx.fillStyle = "#505050"

    answer_ctx.fillRect(
        0, 0,
        answer_canvas.width,
        answer_canvas.height
    )

    # =========================
    # タイル画像の描画
    # =========================
    for y in range(ROWS):

        for x in range(COLS):

            tile = board[y][x]

            if tile and tile.get("image_name"):

                folder = tile.get("folder", "")
                name = tile["image_name"]

                path = f"images/{folder}/{name}"

                img = image_cache.get(path)

                if img is not None:

                    # 駒サイズをセルの80％にする
                    size = int(CELL * 0.8)

                    # セルの中央に配置する
                    offset = (CELL - size) / 2

                    answer_ctx.drawImage(
                        img,
                        x * CELL + offset,
                        y * CELL + offset,
                        size,
                        size
                    )

    # =========================
    # ピース画像の描画
    # =========================
    size = int(CELL * 0.8)
    offset = (CELL - size) / 2

    for y in range(ROWS):

        for x in range(COLS):

            p = answer_board[y][x]

            if p:

                folder = p["folder"]
                name = p["image_name"]

                path = f"player/{folder}/{name}"

                img = image_cache.get(path)

                if img is not None:

                    answer_ctx.drawImage(
                        img,
                        x * CELL + offset,
                        y * CELL + offset,
                        size,
                        size
                    )


    # =========================
    # 完成図の格子線の描画
    # =========================
    if grid_visible:

        answer_ctx.strokeStyle = grid_color
        answer_ctx.lineWidth = grid_width

        answer_ctx.beginPath()

        # 縦の格子線
        for x in range(COLS + 1):

            px = x * CELL

            answer_ctx.moveTo(px, 0)
            answer_ctx.lineTo(px, ROWS * CELL)

        # 横の格子線
        for y in range(ROWS + 1):

            py = y * CELL

            answer_ctx.moveTo(0, py)
            answer_ctx.lineTo(COLS * CELL, py)

        answer_ctx.stroke()

    # # ヒントで選択した完成図のピース
    # if hint_level == 2 and hint_cell is not None:

    #     gx, gy = hint_cell

    #     answer_ctx.strokeStyle = "#00ff00"
    #     answer_ctx.lineWidth = 8

    #     answer_ctx.strokeRect(
    #         gx * CELL + 4,
    #         gy * CELL + 4,
    #         CELL - 8,
    #         CELL - 8
    #     )


# =========================
# 移動方式のボタン表示更新
# =========================
def update_move_buttons():

    one_button = document.getElementById(
        "move_one_button"
    )

    straight_button = document.getElementById(
        "move_straight_button"
    )

    one_button.classList.toggle(
        "move_selected",
        MOVE_MODE == "one"
    )

    straight_button.classList.toggle(
        "move_selected",
        MOVE_MODE == "straight"
    )



# =========================
# ヒントピースの強調表示
# =========================
def draw_hint_piece():

    if hint_level != 2:
        return

    if hint_piece is None:
        return

    x = hint_piece["x"] * CELL
    y = hint_piece["y"] * CELL

    ctx.strokeStyle = "#00ff00"
    ctx.lineWidth = CELL * 0.1

    ctx.strokeRect(
        x + CELL * 0.08,
        y + CELL * 0.08,
        CELL * 0.84,
        CELL * 0.84
    )

# =========================
# 移動方式のボタン表示更新
# =========================
def update_move_buttons():

    one_button = document.getElementById(
        "move_one_button"
    )

    straight_button = document.getElementById(
        "move_straight_button"
    )

    one_button.classList.toggle(
        "move_selected",
        MOVE_MODE == "one"
    )

    straight_button.classList.toggle(
        "move_selected",
        MOVE_MODE == "straight"
    )


# =========================
# 移動方式変更
# =========================
def change_move_mode(mode):

    global MOVE_MODE

    # 同じ移動方式なら変更しない
    if MOVE_MODE == mode:
        return

    MOVE_MODE = mode

    # 初期配置に戻す
    restart_game(None)

    update_move_buttons()

    label = (
        "1コマずつ"
        if MOVE_MODE == "one"
        else "ちょくせん"
    )

    document.getElementById(
        "game_message"
    ).textContent = f"{label}に変更しました"


# =========================
# 1コマずつボタン
# =========================
@when("click", "#move_one_button")
def select_move_one(event):

    change_move_mode("one")


# =========================
# ちょくせんボタン
# =========================
@when("click", "#move_straight_button")
def select_move_straight(event):

    change_move_mode("straight")



# =========================
# 完成図クリック・タップ処理
# =========================
@when("click", "#answer_canvas")
def select_hint(event):

    global hint_piece
    global hint_cell

    message = document.getElementById(
        "game_message"
    )

    # ヒントレベル確認
    if hint_level != 2:

        message.textContent = (
            f"現在のヒントレベル：{hint_level}"
        )

        return

    if not answer_board:
        return

    # 完成図の座標取得
    rect = answer_canvas.getBoundingClientRect()

    if rect.width <= 0 or rect.height <= 0:
        return

    mx = event.offsetX * answer_canvas.width / rect.width
    my = event.offsetY * answer_canvas.height / rect.height

    gx = int(mx // CELL)
    gy = int(my // CELL)

    if not (0 <= gx < COLS and 0 <= gy < ROWS):
        message.textContent = "完成図の範囲外です"
        return

    hint_piece = None
    hint_cell = (gx, gy)

    # 完成図のピースデータ
    answer = answer_board[gy][gx]

    if answer:

        # 碁盤上の対応するピースを探す
        for p in pieces:

            if (
                p["folder"] == answer["folder"]
                and
                p["image_name"] == answer["image_name"]
            ):

                hint_piece = p

                break

    # 検索結果を表示
    if hint_piece is not None:

        message.textContent = (
            f"ヒント：左から{hint_piece['x'] + 1}列、"
            f"上から{hint_piece['y'] + 1}行"
        )

    else:

        message.textContent = "対応するピースが見つかりません"

    # 再描画
    draw_answer_board()
    draw_game()


# =========================
# ガイドを開く
# =========================
@when("click", "#guide_button")
def show_guide(event):

    document.getElementById(
        "guide_popup"
    ).showModal()


# =========================
# ガイドを閉じる
# =========================
@when("click", "#guide_close")
def close_guide(event):

    document.getElementById(
        "guide_popup"
    ).close()



# =========================
# ゲーム開始
# =========================
canvas.width = WIDTH
canvas.height = HEIGHT

draw_game()

await load_map_list()