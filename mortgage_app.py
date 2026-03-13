from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from flask import Flask, render_template_string, request


app = Flask(__name__)


@dataclass
class MortgageResult:
    monthly_payment: float
    total_paid: float
    overpayment: float
    months: int


def calculate_annuity_payment(principal: float, years: float, annual_rate: float) -> tuple[float, int]:
    """Return (monthly_payment, total_months)."""
    months = int(round(years * 12))
    if months <= 0:
        raise ValueError("Срок должен быть больше нуля.")

    monthly_rate = annual_rate / 12 / 100
    if monthly_rate == 0:
        return principal / months, months

    factor = (1 + monthly_rate) ** months
    payment = principal * monthly_rate * factor / (factor - 1)
    return payment, months


def simulate_mortgage(
    principal: float,
    years: float,
    annual_rate: float,
    early_payment_amount: float = 0.0,
    early_payment_month: int | None = None,
    early_strategy: Literal["none", "reduce_term", "reduce_payment"] = "none",
) -> MortgageResult:
    """Simulate mortgage with optional single early payment."""
    base_payment, total_months = calculate_annuity_payment(principal, years, annual_rate)
    monthly_rate = annual_rate / 12 / 100

    # Безпроцентная рассрочка
    if monthly_rate == 0:
        months = total_months
        total_paid = base_payment * months
        return MortgageResult(
            monthly_payment=base_payment,
            total_paid=total_paid,
            overpayment=0.0,
            months=months,
        )

    balance = principal
    month = 0
    total_paid = 0.0
    current_payment = base_payment

    # Без досрочного погашения — обычная аннуитетная схема
    if early_strategy == "none" or early_payment_amount <= 0 or not early_payment_month:
        while balance > 1e-6 and month < total_months + 600:
            month += 1
            interest = balance * monthly_rate
            principal_part = min(current_payment - interest, balance)
            balance -= principal_part
            total_paid += interest + principal_part
        return MortgageResult(
            monthly_payment=base_payment,
            total_paid=total_paid,
            overpayment=total_paid - principal,
            months=month,
        )

    early_payment_month = max(1, min(early_payment_month, total_months))

    if early_strategy == "reduce_term":
        # Платёж фиксированный, срок сокращается
        while balance > 1e-6 and month < total_months + 600:
            month += 1
            interest = balance * monthly_rate
            principal_part = min(current_payment - interest, balance)
            extra = early_payment_amount if month >= early_payment_month else 0.0
            total_payment = principal_part + interest + min(extra, balance - principal_part)

            balance -= principal_part + min(extra, balance - principal_part)
            total_paid += total_payment

        return MortgageResult(
            monthly_payment=base_payment,
            total_paid=total_paid,
            overpayment=total_paid - principal,
            months=month,
        )

    # early_strategy == "reduce_payment"
    # Однократный досрочный платёж в заданный месяц с пересчётом ежемесячного платежа
    while balance > 1e-6 and month < total_months + 600:
        month += 1
        interest = balance * monthly_rate
        principal_part = min(current_payment - interest, balance)
        balance -= principal_part
        total_paid += interest + principal_part

        if month == early_payment_month and early_payment_amount > 0 and balance > 1e-6:
            extra = min(early_payment_amount, balance)
            balance -= extra
            total_paid += extra

            remaining_months = max(1, total_months - month)
            factor = (1 + monthly_rate) ** remaining_months
            current_payment = balance * monthly_rate * factor / (factor - 1)

    return MortgageResult(
        monthly_payment=current_payment,
        total_paid=total_paid,
        overpayment=total_paid - principal,
        months=month,
    )


TEMPLATE = """
<!DOCTYPE html>
<html lang="ru">
<head>
    <meta charset="UTF-8" />
    <title>Ипотечный калькулятор</title>
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <style>
        :root {
            --glass-bg: rgba(255, 255, 255, 0.14);
            --glass-border: rgba(255, 255, 255, 0.28);
            --accent: #4f9cff;
            --accent-soft: rgba(79, 156, 255, 0.28);
            --danger: #ff6b6b;
            --text-main: #f9fafb;
            --text-muted: #cbd5f5;
        }

        * {
            box-sizing: border-box;
        }

        body {
            margin: 0;
            min-height: 100vh;
            font-family: system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
            color: var(--text-main);
            display: flex;
            align-items: center;
            justify-content: center;
            padding: 32px 16px;
            background:
                radial-gradient(circle at 0% 0%, #1a237e, #050816 55%, #000 100%),
                linear-gradient(135deg, #4f46e5 0%, #ec4899 45%, #22c55e 100%);
            background-blend-mode: soft-light, normal;
            overflow: hidden;
        }

        .bg-shapes {
            position: fixed;
            inset: 0;
            overflow: hidden;
            z-index: -1;
            pointer-events: none;
        }

        .shape {
            position: absolute;
            border-radius: 999px;
            filter: blur(40px);
            opacity: 0.38;
            mix-blend-mode: screen;
            animation: float 18s ease-in-out infinite alternate;
        }

        .shape:nth-child(1) {
            width: 360px;
            height: 360px;
            background: radial-gradient(circle, #4f46e5, transparent 70%);
            top: -80px;
            left: -40px;
        }

        .shape:nth-child(2) {
            width: 420px;
            height: 420px;
            background: radial-gradient(circle, #ec4899, transparent 70%);
            bottom: -120px;
            right: -80px;
            animation-delay: 3s;
        }

        .shape:nth-child(3) {
            width: 260px;
            height: 260px;
            background: radial-gradient(circle, #22c55e, transparent 70%);
            top: 40%;
            right: 10%;
            animation-delay: 6s;
        }

        @keyframes float {
            0% {
                transform: translate3d(0, 0, 0) scale(1);
            }
            100% {
                transform: translate3d(50px, -40px, 0) scale(1.1);
            }
        }

        .shell {
            position: relative;
            width: 100%;
            max-width: 1000px;
            border-radius: 28px;
            padding: 1px;
            background: linear-gradient(135deg, rgba(148, 163, 253, 0.65), rgba(239, 68, 68, 0.35), rgba(45, 212, 191, 0.5));
            box-shadow:
                0 24px 80px rgba(15, 23, 42, 0.9),
                0 0 0 1px rgba(148, 163, 253, 0.16);
        }

        .card {
            position: relative;
            border-radius: 27px;
            padding: 22px 22px 20px;
            background: radial-gradient(circle at top left, rgba(248, 250, 252, 0.18), rgba(15, 23, 42, 0.95));
            backdrop-filter: blur(22px) saturate(160%);
            -webkit-backdrop-filter: blur(22px) saturate(160%);
            border: 1px solid rgba(148, 163, 253, 0.32);
            display: grid;
            grid-template-columns: minmax(0, 3fr) minmax(0, 2fr);
            gap: 20px;
        }

        @media (max-width: 820px) {
            .card {
                grid-template-columns: minmax(0, 1fr);
                padding: 18px 16px 18px;
            }
        }

        .card-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 16px;
            margin-bottom: 16px;
        }

        .title-block h1 {
            margin: 0;
            font-size: clamp(20px, 2.2vw, 24px);
            letter-spacing: 0.03em;
        }

        .title-block p {
            margin: 4px 0 0;
            font-size: 13px;
            color: var(--text-muted);
        }

        .mode-toggle {
            display: inline-flex;
            position: relative;
            border-radius: 999px;
            padding: 2px;
            background: rgba(15, 23, 42, 0.9);
            box-shadow: 0 10px 30px rgba(15, 23, 42, 0.75);
        }

        .mode-toggle button {
            position: relative;
            border: none;
            border-radius: 999px;
            padding: 7px 14px;
            background: transparent;
            color: var(--text-muted);
            font-size: 12px;
            letter-spacing: 0.06em;
            text-transform: uppercase;
            cursor: pointer;
            z-index: 1;
            transition: color 0.22s ease;
        }

        .mode-toggle button.active {
            color: #0b1020;
        }

        .mode-toggle .pill {
            position: absolute;
            top: 2px;
            bottom: 2px;
            width: 50%;
            border-radius: 999px;
            background: linear-gradient(135deg, #dbeafe, #60a5fa);
            box-shadow: 0 10px 30px rgba(37, 99, 235, 0.9);
            transform: translateX(0);
            transition: transform 0.22s ease;
        }

        .mode-toggle.installment .pill {
            transform: translateX(100%);
        }

        form {
            display: flex;
            flex-direction: column;
            gap: 14px;
            margin-top: 6px;
        }

        .field {
            display: flex;
            flex-direction: column;
            gap: 6px;
        }

        .field-row {
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
        }

        @media (max-width: 640px) {
            .field-row {
                grid-template-columns: minmax(0, 1fr);
            }
        }

        label {
            font-size: 13px;
            color: var(--text-muted);
        }

        .input-wrap {
            position: relative;
        }

        input[type="number"] {
            width: 100%;
            padding: 9px 11px;
            border-radius: 11px;
            border: 1px solid rgba(148, 163, 253, 0.55);
            background: rgba(15, 23, 42, 0.9);
            color: var(--text-main);
            font-size: 14px;
            outline: none;
            transition: border-color 0.18s ease, box-shadow 0.18s ease, background 0.18s ease;
        }

        input[type="number"]:focus {
            border-color: var(--accent);
            box-shadow: 0 0 0 1px rgba(59, 130, 246, 0.6);
            background: rgba(15, 23, 42, 0.98);
        }

        .suffix {
            position: absolute;
            right: 10px;
            top: 50%;
            transform: translateY(-50%);
            font-size: 12px;
            color: var(--text-muted);
            pointer-events: none;
        }

        .section-label {
            margin-top: 4px;
            margin-bottom: 4px;
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: rgba(148, 163, 253, 0.8);
        }

        .rate-section {
            transition: max-height 0.25s ease, opacity 0.25s ease, transform 0.25s ease;
            overflow: hidden;
        }

        .rate-section.hidden {
            max-height: 0;
            opacity: 0;
            transform: translateY(-6px);
            pointer-events: none;
        }

        .rate-section.visible {
            max-height: 140px;
            opacity: 1;
            transform: translateY(0);
        }

        .early-block {
            margin-top: 2px;
            padding: 10px 11px 11px;
            border-radius: 16px;
            border: 1px solid rgba(148, 163, 253, 0.6);
            background: linear-gradient(135deg, rgba(15, 23, 42, 0.98), rgba(15, 23, 42, 0.9));
            box-shadow:
                0 14px 40px rgba(15, 23, 42, 0.9),
                inset 0 0 0 1px rgba(15, 23, 42, 0.9);
        }

        .early-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            gap: 8px;
            margin-bottom: 8px;
        }

        .early-title {
            font-size: 12px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: rgba(148, 163, 253, 0.9);
        }

        .toggle {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 12px;
            color: var(--text-muted);
            cursor: pointer;
        }

        .toggle input {
            appearance: none;
            width: 28px;
            height: 16px;
            border-radius: 999px;
            background: rgba(30, 64, 175, 0.7);
            position: relative;
            outline: none;
            cursor: pointer;
            transition: background 0.18s ease;
        }

        .toggle input::after {
            content: "";
            position: absolute;
            width: 12px;
            height: 12px;
            border-radius: 999px;
            background: #e5e7eb;
            top: 2px;
            left: 2px;
            transition: transform 0.18s ease, background 0.18s ease;
            box-shadow: 0 4px 12px rgba(15, 23, 42, 0.7);
        }

        .toggle input:checked {
            background: var(--accent);
        }

        .toggle input:checked::after {
            transform: translateX(12px);
            background: #0f172a;
        }

        .early-body {
            display: grid;
            grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr);
            gap: 10px;
            margin-top: 4px;
        }

        @media (max-width: 640px) {
            .early-body {
                grid-template-columns: minmax(0, 1fr);
            }
        }

        .strategy-row {
            display: flex;
            flex-direction: column;
            gap: 6px;
            margin-top: 6px;
        }

        .strategy-options {
            display: flex;
            flex-wrap: wrap;
            gap: 6px;
            font-size: 12px;
            color: var(--text-muted);
        }

        .strategy-options label {
            display: inline-flex;
            align-items: center;
            gap: 5px;
            padding: 4px 8px;
            border-radius: 999px;
            border: 1px solid rgba(148, 163, 253, 0.4);
            background: rgba(15, 23, 42, 0.7);
            cursor: pointer;
        }

        .strategy-options input[type="radio"] {
            accent-color: #60a5fa;
        }

        .actions {
            display: flex;
            flex-wrap: wrap;
            gap: 10px;
            margin-top: 12px;
        }

        button[type="submit"],
        .ghost-btn {
            border-radius: 999px;
            padding: 9px 18px;
            font-size: 13px;
            border: none;
            cursor: pointer;
            display: inline-flex;
            align-items: center;
            gap: 8px;
            white-space: nowrap;
        }

        button[type="submit"] {
            background: radial-gradient(circle at top left, #bfdbfe, #60a5fa);
            color: #0b1020;
            font-weight: 600;
            box-shadow:
                0 14px 40px rgba(37, 99, 235, 0.8),
                0 0 0 1px rgba(191, 219, 254, 0.8);
            text-transform: uppercase;
            letter-spacing: 0.16em;
        }

        .ghost-btn {
            background: rgba(15, 23, 42, 0.85);
            color: var(--text-muted);
            border: 1px solid rgba(148, 163, 253, 0.35);
        }

        .ghost-btn span {
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
        }

        .results {
            position: relative;
            border-radius: 20px;
            padding: 14px 16px 12px;
            background: var(--glass-bg);
            border: 1px solid var(--glass-border);
            box-shadow:
                0 18px 40px rgba(15, 23, 42, 0.9),
                inset 0 0 0 1px rgba(148, 163, 253, 0.22);
            overflow: hidden;
        }

        .results::before {
            content: "";
            position: absolute;
            inset: -50%;
            background:
                conic-gradient(from 200deg, rgba(96, 165, 250, 0.5), transparent 40%, rgba(244, 114, 182, 0.6), transparent 70%, rgba(56, 189, 248, 0.7));
            opacity: 0.45;
            mix-blend-mode: soft-light;
            animation: rotateGlow 22s linear infinite;
        }

        @keyframes rotateGlow {
            to { transform: rotate(1turn); }
        }

        .results-inner {
            position: relative;
            z-index: 1;
        }

        .results-header {
            display: flex;
            align-items: baseline;
            justify-content: space-between;
            gap: 10px;
        }

        .results-header h2 {
            margin: 0;
            font-size: 17px;
        }

        .badge {
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            padding: 3px 9px;
            border-radius: 999px;
            border: 1px solid rgba(191, 219, 254, 0.8);
            background: rgba(15, 23, 42, 0.9);
            color: rgba(191, 219, 254, 0.98);
        }

        .metrics {
            margin-top: 10px;
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 10px;
            font-size: 13px;
        }

        @media (max-width: 640px) {
            .metrics {
                grid-template-columns: minmax(0, 1fr);
            }
        }

        .metric {
            padding: 8px 10px;
            border-radius: 14px;
            background: rgba(15, 23, 42, 0.9);
            border: 1px solid rgba(148, 163, 253, 0.4);
        }

        .metric-label {
            font-size: 11px;
            text-transform: uppercase;
            letter-spacing: 0.16em;
            color: var(--text-muted);
            margin-bottom: 4px;
        }

        .metric-value {
            font-size: 15px;
        }

        .metric-muted {
            font-size: 12px;
            color: var(--text-muted);
            margin-top: 2px;
        }

        .note {
            margin-top: 10px;
            font-size: 12px;
            color: var(--text-muted);
        }

        .error {
            margin-top: 8px;
            font-size: 12px;
            color: var(--danger);
        }
    </style>
</head>
<body>
    <div class="bg-shapes">
        <div class="shape"></div>
        <div class="shape"></div>
        <div class="shape"></div>
    </div>
    <div class="shell">
        <div class="card">
            <div>
                <div class="card-header">
                    <div class="title-block">
                        <h1>Ипотечный калькулятор</h1>
                        <p>Аннуитетные платежи, рассрочка и досрочное погашение в одном экране.</p>
                    </div>
                    <div class="mode-toggle" id="modeToggle">
                        <div class="pill"></div>
                        <button type="button" data-mode="credit" class="active">Кредит</button>
                        <button type="button" data-mode="installment">Рассрочка</button>
                    </div>
                </div>

                <form method="post" novalidate>
                    <input type="hidden" name="mode" id="modeInput" value="{{ mode or 'credit' }}">

                    <div class="section-label">Основные параметры</div>

                    <div class="field">
                        <label for="amount">Сумма кредита</label>
                        <div class="input-wrap">
                            <input type="number" step="1000" min="1" id="amount" name="amount"
                                   value="{{ amount or '' }}" required />
                            <span class="suffix">₽</span>
                        </div>
                    </div>

                    <div class="field-row">
                        <div class="field">
                            <label for="years">Срок</label>
                            <div class="input-wrap">
                                <input type="number" step="0.5" min="0.5" id="years" name="years"
                                       value="{{ years or '' }}" required />
                                <span class="suffix">лет</span>
                            </div>
                        </div>

                        <div class="field rate-section {{ 'hidden' if (mode == 'installment') else 'visible' }}" id="rateSection">
                            <label for="rate">Ставка</label>
                            <div class="input-wrap">
                                <input type="number" step="0.1" min="0" id="rate" name="rate"
                                       value="{{ rate or '' }}" />
                                <span class="suffix">% годовых</span>
                            </div>
                        </div>
                    </div>

                    <div class="early-block">
                        <div class="early-header">
                            <div class="early-title">Досрочное погашение</div>
                            <label class="toggle">
                                <input type="checkbox" id="earlyToggle" name="early_enabled"
                                       {% if early_enabled %}checked{% endif %} />
                                <span>Учитывать досрочные платежи</span>
                            </label>
                        </div>

                        <div id="earlyContent">
                            <div class="early-body">
                                <div class="field">
                                    <label for="early_amount">Сумма досрочного платежа</label>
                                    <div class="input-wrap">
                                        <input type="number" step="1000" min="0" id="early_amount" name="early_amount"
                                               value="{{ early_amount or '' }}" />
                                        <span class="suffix">₽</span>
                                    </div>
                                </div>
                                <div class="field">
                                    <label for="early_month">Месяц внесения</label>
                                    <div class="input-wrap">
                                        <input type="number" step="1" min="1" id="early_month" name="early_month"
                                               value="{{ early_month or '' }}" />
                                        <span class="suffix">№ месяца</span>
                                    </div>
                                </div>
                            </div>

                            <div class="strategy-row">
                                <label class="section-label" style="margin-top: 6px;">Стратегия</label>
                                <div class="strategy-options">
                                    <label>
                                        <input type="radio" name="strategy" value="reduce_term"
                                               {% if strategy == 'reduce_term' %}checked{% endif %} />
                                        <span>Уменьшать срок</span>
                                    </label>
                                    <label>
                                        <input type="radio" name="strategy" value="reduce_payment"
                                               {% if strategy == 'reduce_payment' %}checked{% endif %} />
                                        <span>Уменьшать платёж</span>
                                    </label>
                                </div>
                            </div>
                        </div>
                    </div>

                    <div class="actions">
                        <button type="submit">
                            <span>Рассчитать</span>
                        </button>
                        <button type="button" class="ghost-btn" id="clearBtn">
                            <span>Сбросить</span>
                        </button>
                    </div>

                    {% if error %}
                        <div class="error">{{ error }}</div>
                    {% endif %}
                </form>
            </div>

            <div class="results">
                <div class="results-inner">
                    <div class="results-header">
                        <h2>Результаты</h2>
                        <div class="badge">
                            {% if mode == 'installment' %}
                                Рассрочка 0%
                            {% else %}
                                Аннуитетный платёж
                            {% endif %}
                        </div>
                    </div>

                    {% if result %}
                        <div class="metrics">
                            <div class="metric">
                                <div class="metric-label">Ежемесячный платёж</div>
                                <div class="metric-value">
                                    {{ "{:,.0f}".format(result.monthly_payment).replace(",", " ") }} ₽
                                </div>
                                <div class="metric-muted">
                                    Срок: {{ result.months }} мес.
                                </div>
                            </div>
                            <div class="metric">
                                <div class="metric-label">Переплата</div>
                                <div class="metric-value">
                                    {% if result.overpayment <= 0.5 %}
                                        0 ₽
                                    {% else %}
                                        {{ "{:,.0f}".format(result.overpayment).replace(",", " ") }} ₽
                                    {% endif %}
                                </div>
                                <div class="metric-muted">
                                    Всего к выплате:
                                    {{ "{:,.0f}".format(result.total_paid).replace(",", " ") }} ₽
                                </div>
                            </div>
                        </div>
                    {% else %}
                        <p class="note">
                            Заполните параметры слева и нажмите «Рассчитать», чтобы увидеть сумму ежемесячного платежа и общую переплату.
                        </p>
                    {% endif %}

                    <p class="note">
                        Расчёт носит ориентировочный характер и не учитывает страхование, комиссии и прочие возможные платежи банка.
                    </p>
                </div>
            </div>
        </div>
    </div>

    <script>
        const modeToggle = document.getElementById("modeToggle");
        const modeInput = document.getElementById("modeInput");
        const rateSection = document.getElementById("rateSection");
        const clearBtn = document.getElementById("clearBtn");
        const earlyToggle = document.getElementById("earlyToggle");
        const earlyContent = document.getElementById("earlyContent");

        function updateModeUI(mode) {
            const buttons = modeToggle.querySelectorAll("button[data-mode]");
            buttons.forEach(btn => {
                btn.classList.toggle("active", btn.dataset.mode === mode);
            });
            modeToggle.classList.toggle("installment", mode === "installment");
            if (mode === "installment") {
                rateSection.classList.add("hidden");
                rateSection.classList.remove("visible");
            } else {
                rateSection.classList.add("visible");
                rateSection.classList.remove("hidden");
            }
            modeInput.value = mode;
        }

        modeToggle.addEventListener("click", (e) => {
            const btn = e.target.closest("button[data-mode]");
            if (!btn) return;
            const mode = btn.dataset.mode;
            updateModeUI(mode);
            if (mode === "installment") {
                const rateInput = document.getElementById("rate");
                if (rateInput) {
                    rateInput.value = "0";
                }
            }
        });

        function updateEarlyUI() {
            const enabled = earlyToggle.checked;
            earlyContent.style.opacity = enabled ? "1" : "0.35";
            earlyContent.style.pointerEvents = enabled ? "auto" : "none";
        }

        earlyToggle.addEventListener("change", updateEarlyUI);
        updateEarlyUI();

        clearBtn.addEventListener("click", () => {
            document.getElementById("amount").value = "";
            document.getElementById("years").value = "";
            const rateInput = document.getElementById("rate");
            if (rateInput) rateInput.value = "";
            document.getElementById("early_amount").value = "";
            document.getElementById("early_month").value = "";
            earlyToggle.checked = false;
            updateEarlyUI();
        });

        // Инициализация режима из скрытого поля
        updateModeUI(modeInput.value || "credit");
    </script>
</body>
</html>
"""


@app.route("/", methods=["GET", "POST"])
def index():
    result: MortgageResult | None = None
    error: str | None = None

    mode = "credit"
    amount = years = rate = None
    early_amount = early_month = None
    early_enabled = False
    strategy = "reduce_term"

    if request.method == "POST":
        try:
            mode = request.form.get("mode") or "credit"

            amount_str = (request.form.get("amount") or "").replace(" ", "").replace(",", ".")
            years_str = (request.form.get("years") or "").replace(" ", "").replace(",", ".")
            rate_str = (request.form.get("rate") or "").replace(" ", "").replace(",", ".")

            amount = float(amount_str)
            years = float(years_str)

            if mode == "installment":
                rate_value = 0.0
                rate = 0.0
            else:
                rate_value = float(rate_str or 0.0)
                rate = rate_value

            early_enabled = bool(request.form.get("early_enabled"))
            strategy = request.form.get("strategy") or "reduce_term"
            if strategy not in {"reduce_term", "reduce_payment"}:
                strategy = "reduce_term"

            if early_enabled:
                early_amount_str = (request.form.get("early_amount") or "").replace(" ", "").replace(",", ".")
                early_month_str = (request.form.get("early_month") or "").replace(" ", "").replace(",", ".")
                early_amount = float(early_amount_str or 0.0)
                early_month = int(float(early_month_str or 1))
                early_strategy = strategy
            else:
                early_amount = 0.0
                early_month = None
                early_strategy = "none"

            if amount <= 0 or years <= 0:
                raise ValueError("Сумма и срок должны быть больше нуля.")
            if rate_value < 0:
                raise ValueError("Ставка не может быть отрицательной.")

            result = simulate_mortgage(
                principal=amount,
                years=years,
                annual_rate=rate_value,
                early_payment_amount=early_amount or 0.0,
                early_payment_month=early_month,
                early_strategy=early_strategy,  # type: ignore[arg-type]
            )
        except ValueError as exc:
            error = str(exc)

    return render_template_string(
        TEMPLATE,
        result=result,
        error=error,
        mode=mode,
        amount=amount,
        years=years,
        rate=rate,
        early_amount=early_amount,
        early_month=early_month,
        early_enabled=early_enabled,
        strategy=strategy,
    )


if __name__ == "__main__":
    app.run(debug=True)

