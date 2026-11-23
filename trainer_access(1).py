"""Общий вход в тренажёр и смена пароля руководителем."""
import hashlib
import hmac
import secrets

import requests
import streamlit as st


def _digest(password, salt):
    return hashlib.pbkdf2_hmac("sha256", password.encode(), salt, 600_000).hex()


def _same(left, right):
    return hmac.compare_digest(left.encode(), right.encode())


def _change_password(url, headers, manager_password):
    with st.expander("Сменить пароль входа · для руководителей"):
        with st.form("change_trainer_password", clear_on_submit=True):
            manager = st.text_input("Пароль раздела «Результаты сотрудников»", type="password")
            new = st.text_input("Новый пароль тренажёра", type="password", max_chars=256)
            repeat = st.text_input("Повторите новый пароль", type="password", max_chars=256)
            submit = st.form_submit_button("Сохранить новый пароль")
        if not submit:
            return
        if not manager_password or not _same(manager, manager_password):
            st.error("Пароль раздела результатов не подошёл.")
            return
        if len(new.strip()) < 8 or new != repeat or new != new.strip():
            st.error("Введите один и тот же пароль дважды: минимум 8 символов, без пробелов по краям.")
            return
        if _same(new, manager_password):
            st.error("Выберите пароль, отличный от пароля раздела результатов.")
            return
        salt = secrets.token_bytes(16)
        try:
            response = requests.post(
                url,
                headers={**headers, "Prefer": "resolution=merge-duplicates,return=minimal"},
                json={"id": 1, "salt": salt.hex(), "digest": _digest(new, salt)},
                timeout=10,
            )
            response.raise_for_status()
        except requests.RequestException:
            st.error("Не удалось подтвердить сохранение. Проверьте вход в новой вкладке.")
            st.stop()
        st.session_state.pop("trainer_access_version", None)
        st.session_state["trainer_password_changed"] = True
        st.rerun()


def require_trainer_access(get_secret):
    base = get_secret("SUPABASE_URL").rstrip("/")
    key = get_secret("SUPABASE_SECRET_KEY")
    if not base or not key:
        st.error("Для входа заполните SUPABASE_URL и SUPABASE_SECRET_KEY в Secrets.")
        st.stop()
    url = base + "/rest/v1/medpred_access"
    headers = {"apikey": key}
    try:
        response = requests.get(url, headers=headers, params={"id": "eq.1", "select": "salt,digest"}, timeout=10)
        response.raise_for_status()
        rows = response.json()
        initial = ""
        if rows:
            salt = bytes.fromhex(rows[0]["salt"])
            version = rows[0]["digest"]
            if len(salt) != 16 or len(bytes.fromhex(version)) != 32:
                raise ValueError("Invalid password record")
        else:
            initial = get_secret("APP_PASSWORD")
            salt = None
            version = "initial-" + hashlib.sha256(initial.encode()).hexdigest()
    except (requests.RequestException, ValueError, TypeError, KeyError):
        st.error("Не удалось прочитать настройки входа. Проверьте подключение и таблицу medpred_access.")
        st.stop()

    if st.session_state.pop("trainer_password_changed", False):
        st.success("Пароль сохранён. Введите новый пароль для входа.")
    authenticated = st.session_state.get("trainer_access_version") == version
    if not authenticated:
        st.title("Вход в СПИН-тренажёр")
        with st.form("trainer_sign_in", clear_on_submit=True):
            entered = st.text_input("Пароль для входа", type="password")
            submitted = st.form_submit_button("Войти")
        if submitted:
            valid = (_same(entered, initial) if salt is None
                     else hmac.compare_digest(_digest(entered, salt), version))
            if entered and valid:
                st.session_state["trainer_access_version"] = version
                st.rerun()
            st.error("Пароль не подошёл.")
    if authenticated:
        with st.sidebar:
            _change_password(url, headers, get_secret("RESULTS_PASSWORD"))
    else:
        _change_password(url, headers, get_secret("RESULTS_PASSWORD"))
        st.stop()
