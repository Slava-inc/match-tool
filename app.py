import streamlit as st
from matcher import Matcher
import pandas as pd

st.title("Сопоставление сметы и УПД")

# --- Новый блок: ввод диапазона строк и порога схожести ---
with st.expander("Настройки"):
    use_range = st.checkbox("Обработать только определённый диапазон строк", value=False)
    if use_range:
        start_row = st.number_input("Начальная строка (начиная с 1)", min_value=1, value=10, step=1) - 1 # Переводим в 0-индекс
        end_row = st.number_input("Конечная строка (включительно, начиная с 1)", min_value=1, value=100, step=1) - 1 # Переводим в 0-индекс
    else:
        start_row = None
        end_row = None

    # Настройка порога схожести
    similarity_threshold = st.slider("Минимальный порог схожести", min_value=0.0, max_value=1.0, value=0.3, step=0.01)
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
    m.find_matches(top_k=10) # Увеличим top_k, чтобы учесть фильтрацию

    results = []

    # --- ЦИКЛ ОБРАБОТКИ СОПОСТАВЛЕНИЙ ---
    # Теперь можно итерироваться по m.matches, так как m создан и find_matches вызван
    for i, item in enumerate(m.matches):
        smeta_row = item['smeta_row']
        all_candidates = item['candidates'] # Все кандидаты от find_matches

        # Фильтруем кандидатов по порогу схожести
        filtered_candidates = [c for c in all_candidates if c['score'] >= similarity_threshold]

        st.subheader(f"Смета: {smeta_row['Наименование']}")

        # --- Блок отображения данных из склада (upd) под сметой ---
        # Показываем данные для первого кандидата из ОТФИЛЬТРОВАННОГО списка (с наивысшим баллом после фильтрации)
        if filtered_candidates:
            top_candidate = filtered_candidates[0]
            upd_data = top_candidate['upd_row']
            # Пример логики выделения цветом (условие произвольное, настраивайте по ТЗ)
            # Например, зелёный если score > 0.8, оранжевый если >= порога, красный если ниже (но этого не должно быть)
            if top_candidate['score'] > 0.8:
                color = "green"
            elif top_candidate['score'] >= similarity_threshold:
                color = "orange"
            else:
                color = "red" # Теоретически, этого не должно быть из-за фильтрации

            st.markdown(
                f"<div style='color:{color}; padding: 5px; border: 1px solid {color};'>"
                f"**Склад:** {upd_data['Наименование']}<br>"
                f"**Кол-во:** {upd_data['Количество']}<br>"
                f"**Средняя цена:** {upd_data['Средняя цена']:.2f}<br>"
                f"**Разница:** {0} <!-- Замените на реальную логику разницы из ТЗ -->"
                f"</div>",
                unsafe_allow_html=True
            )
        else:
            # Если после фильтрации нет кандидатов
            st.markdown(
                f"<div style='color:red; padding: 5px; border: 1px solid red;'>"
                f"**Нет подходящих совпадений по заданному порогу ({similarity_threshold:.2f})**"
                f"</div>",
                unsafe_allow_html=True
            )


        # Формируем список опций для selectbox только из отфильтрованных кандидатов
        options = [f"[{c['score']:.3f}] {c['upd_row']['Наименование']}" for c in filtered_candidates]

        # Если нет кандидатов, selectbox не создаем, а просто сообщаем
        if not options:
            selected = None
            st.write("Нет предложений для выбора.")
        else:
            # Создаем selectbox с уникальным ключом
            selected = st.selectbox(
                "Выберите совпадение:",
                options=options,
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
            if selected is not None and filtered_candidates: # Убедимся, что есть что выбирать
                try:
                    # Находим индекс выбранного элемента в ОТФИЛЬТРОВАННОМ списке
                    idx_filtered = options.index(selected)
                    # Находим соответствующий элемент в ОТФИЛЬТРОВАННОМ списке candidates
                    selected_candidate = filtered_candidates[idx_filtered]
                    # Используем его данные
                    selected_upd = selected_candidate['upd_row']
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
                except ValueError:
                    # Это может произойти, если selected не найден в options (маловероятно при текущей логике)
                    st.error("Выбранная опция больше не доступна.")
            else:
                st.warning("Нет доступных кандидатов для подтверждения.")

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

