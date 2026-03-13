import math
import secrets
import string
import tkinter as tk
from tkinter import ttk


AMBIGUOUS_CHARS = "Il1O0|`'"
SPECIAL_CHARS = "!@#$%^&*()-_=+[]{}:;,.?/\\"


def build_charset(
    use_lower: bool,
    use_upper: bool,
    use_digits: bool,
    use_special: bool,
    exclude_ambiguous: bool,
) -> str:
    parts = []
    if use_lower:
        parts.append(string.ascii_lowercase)
    if use_upper:
        parts.append(string.ascii_uppercase)
    if use_digits:
        parts.append(string.digits)
    if use_special:
        parts.append(SPECIAL_CHARS)

    charset = "".join(parts)
    if exclude_ambiguous:
        charset = "".join(ch for ch in charset if ch not in AMBIGUOUS_CHARS)
    return charset


def generate_password(length: int, charset: str) -> str:
    if length < 4:
        raise ValueError("Длина должна быть не меньше 4 символов.")
    if not charset:
        raise ValueError("Выберите хотя бы один тип символов.")
    return "".join(secrets.choice(charset) for _ in range(length))


def estimate_strength(password: str, charset_size: int) -> tuple[str, str]:
    if not password or charset_size < 2:
        return "Очень слабый", "#c62828"

    entropy = len(password) * math.log2(charset_size)
    if entropy < 40:
        return "Слабый", "#e65100"
    if entropy < 60:
        return "Средний", "#f9a825"
    if entropy < 80:
        return "Сильный", "#2e7d32"
    return "Очень сильный", "#1b5e20"


class PasswordGeneratorApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("Генератор паролей")
        self.root.geometry("560x360")
        self.root.minsize(520, 320)

        self.length_var = tk.IntVar(value=16)
        self.lower_var = tk.BooleanVar(value=True)
        self.upper_var = tk.BooleanVar(value=True)
        self.digits_var = tk.BooleanVar(value=True)
        self.special_var = tk.BooleanVar(value=True)
        self.exclude_ambiguous_var = tk.BooleanVar(value=True)
        self.password_var = tk.StringVar()
        self.status_var = tk.StringVar(value="Выберите параметры и нажмите «Сгенерировать».")
        self.strength_var = tk.StringVar(value="Сложность: -")

        self._build_ui()

    def _build_ui(self) -> None:
        main = ttk.Frame(self.root, padding=16)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)

        settings = ttk.LabelFrame(main, text="Параметры", padding=12)
        settings.grid(row=0, column=0, sticky="ew")
        settings.columnconfigure(1, weight=1)

        ttk.Label(settings, text="Длина:").grid(row=0, column=0, sticky="w")
        length_spin = ttk.Spinbox(settings, from_=4, to=128, textvariable=self.length_var, width=8)
        length_spin.grid(row=0, column=1, sticky="w")

        ttk.Checkbutton(settings, text="Строчные (a-z)", variable=self.lower_var).grid(
            row=1, column=0, sticky="w", pady=(8, 0)
        )
        ttk.Checkbutton(settings, text="Заглавные (A-Z)", variable=self.upper_var).grid(
            row=1, column=1, sticky="w", pady=(8, 0)
        )
        ttk.Checkbutton(settings, text="Цифры (0-9)", variable=self.digits_var).grid(
            row=2, column=0, sticky="w"
        )
        ttk.Checkbutton(settings, text="Спецсимволы", variable=self.special_var).grid(
            row=2, column=1, sticky="w"
        )
        ttk.Checkbutton(
            settings,
            text="Исключить похожие символы (I, l, 1, O, 0...)",
            variable=self.exclude_ambiguous_var,
        ).grid(row=3, column=0, columnspan=2, sticky="w", pady=(6, 0))

        output = ttk.LabelFrame(main, text="Результат", padding=12)
        output.grid(row=1, column=0, sticky="nsew", pady=(12, 0))
        output.columnconfigure(0, weight=1)
        main.rowconfigure(1, weight=1)

        self.password_entry = ttk.Entry(output, textvariable=self.password_var, font=("Consolas", 12))
        self.password_entry.grid(row=0, column=0, sticky="ew")

        buttons = ttk.Frame(output)
        buttons.grid(row=1, column=0, sticky="w", pady=(10, 0))
        ttk.Button(buttons, text="Сгенерировать", command=self.on_generate).grid(row=0, column=0, padx=(0, 8))
        ttk.Button(buttons, text="Копировать", command=self.on_copy).grid(row=0, column=1)

        strength_label = ttk.Label(output, textvariable=self.strength_var, font=("Segoe UI", 10, "bold"))
        strength_label.grid(row=2, column=0, sticky="w", pady=(12, 0))
        self.strength_label = strength_label

        status = ttk.Label(main, textvariable=self.status_var, foreground="#555555")
        status.grid(row=2, column=0, sticky="w", pady=(10, 0))

    def on_generate(self) -> None:
        try:
            length = int(self.length_var.get())
            charset = build_charset(
                self.lower_var.get(),
                self.upper_var.get(),
                self.digits_var.get(),
                self.special_var.get(),
                self.exclude_ambiguous_var.get(),
            )
            password = generate_password(length, charset)
        except ValueError as exc:
            self.status_var.set(f"Ошибка: {exc}")
            return

        self.password_var.set(password)
        strength_text, strength_color = estimate_strength(password, len(charset))
        self.strength_var.set(f"Сложность: {strength_text}")
        self.strength_label.configure(foreground=strength_color)
        self.status_var.set("Пароль успешно сгенерирован.")

    def on_copy(self) -> None:
        password = self.password_var.get()
        if not password:
            self.status_var.set("Сначала сгенерируйте пароль.")
            return
        self.root.clipboard_clear()
        self.root.clipboard_append(password)
        self.root.update()
        self.status_var.set("Пароль скопирован в буфер обмена.")


if __name__ == "__main__":
    app_root = tk.Tk()
    app = PasswordGeneratorApp(app_root)
    app_root.mainloop()
