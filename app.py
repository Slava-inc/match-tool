import streamlit as st
from matcher import Matcher
import pandas as pd

st.title("Сопоставление сметы и УПД")

# --- Новый блок: ввод диапазона строк ---
with st.expander("Настройки диапазона сметы"):
    use_range = st.checkbox("Обработать только определённый диапазон строк", value=False)
    if use_range:
        start_row = st.number_input("Начальная строка (начиная с 1)", min_value=1, value=10, step=1) - 1 # Переводим в 0-индекс
        end_row = st.number_input("Конечная строка (включительно, начиная с 1)", min_value=1, value=100, step=1) - 1 # Переводим в 0-индекс
    else:
        start_row = None
        end_row = None
# --- Конец нового блока ---

uploaded_smeta = st.file_uploader("Загрузите смету (Excel)", type=["xlsx"])
uploaded_upd = st.file_uploader("Загрузите УПД (Excel)", type=["xlsx"])

# Проверяем, загружены ли файлы
if uploaded_smeta and uploaded_upd:
    # Создаем экземпляр Matcher
    m = Matcher()
    # Загружаем данные
    m.load_data(uploaded_smeta, uploaded_upd, smeta_range=(start_row, end_row))
    # Вызываем find_matches(), чтобы сгенерировать список matches
    m.find_matches(top_k=5)

    results = []

    # --- ЦИКЛ ОБРАБОТКИ СОПОСТАВЛЕНИЙ ---
    # Теперь можно итерироваться по m.matches, так как m создан и find_matches вызван
    for i, item in enumerate(m.matches):
        smeta_row = item['smeta_row']
        candidates = item['candidates']

        st.subheader(f"Смета: {smeta_row['Наименование']}")

        # --- Блок отображения данных из склада (upd) под сметой ---
        # Пока показываем данные для первого кандидата (с наивысшим баллом)
        if candidates:
            top_candidate = candidates[0]
            upd_data = top_candidate['upd_row']
            # Пример логики выделения цветом (условие произвольное, настраивайте по ТЗ)
            color = "green" if top_candidate['score'] > 0.8 else "orange"
            st.markdown(
                f"<div style='color:{color}; padding: 5px; border: 1px solid {color};'>"
                f"**Склад:** {upd_data['Наименование']}<br>"
                f"**Кол-во:** {upd_data['Количество']}<br>"
                f"**Средняя цена:** {upd_data['Средняя цена']:.2f}<br>"
                f"**Разница:** {0} <!-- Замените на реальную логику разницы из ТЗ -->"
                f"</div>",
                unsafe_allow_html=True
            )

        # Создаем selectbox с уникальным ключом
        selected = st.selectbox(
            "Выберите совпадение:",
            options=[f"[{c['score']:.3f}] {c['upd_row']['Наименование']}" for c in candidates],
            format_func=lambda x: x,
            key=f"selectbox_{i}"
        )

        # Добавляем кнопки под selectbox
        col1, col2, col3, col4 = st.columns(4)
        with col1:
            confirm_btn = st.button("Подтвердить", key=f"confirm_{i}")
        with col2:
            next_btn = st.button("Далее", key=f"next_{i}")
        with col3:
            not_in_list_btn = st.button("Нет в списке", key=f"not_in_list_{i}")
        with col4:
            skip_btn = st.button("Оставить без изменения", key=f"skip_{i}")

        # Логика обработки кнопок
        if confirm_btn:
            idx = [f"[{c['score']:.3f}] {c['upd_row']['Наименование']}" for c in candidates].index(selected)
            selected_upd = candidates[idx]['upd_row']
            results.append({
                'Смета': smeta_row['Наименование'],
                'УПД': selected_upd['Наименование'],
                'Количество': selected_upd['Количество'],
                'Цена': selected_upd['Цена'],
                'Средняя цена': selected_upd['Средняя цена'],
                'Разница': 0,  # Замените на логику из Приложения 4
                'Статус': 'Подтверждено'
            })
            st.success("Позиция подтверждена")
        elif next_btn:
            st.info("Переход к следующей позиции")
        elif not_in_list_btn:
            results.append({
                'Смета': smeta_row['Наименование'],
                'УПД': 'Нет в списке',
                'Количество': 0,
                'Цена': 0,
                'Средняя цена': 0,
                'Разница': 0,
                'Статус': 'Нет в списке'
            })
            st.warning("Позиция отмечена как 'Нет в списке'")
        elif skip_btn:
            st.info("Позиция оставлена без изменения")
        else:
            # Если кнопка не нажата, просто продолжаем цикл
            pass
    # --- Конец цикла обработки ---

    if st.button("Сохранить результат"):
        df_result = pd.DataFrame(results)
        df_result.to_excel("результат.xlsx", index=False)
        st.success("Файл сохранён: результат.xlsx")
else:
    # Если файлы не загружены, показываем сообщение
    st.info("Пожалуйста, загрузите файлы сметы и УПД.")
