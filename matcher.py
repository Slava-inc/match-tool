import pandas as pd
from sentence_transformers import SentenceTransformer
import faiss
import numpy as np
import re

def normalize_text(text):
    """Функция нормализации текста для лучшего сопоставления."""
    if pd.isna(text):
        return ""
    # Приводим к нижнему регистру
    text = str(text).lower()
    # Удаляем лишние пробелы
    text = re.sub(r'\s+', ' ', text.strip())
    # Удаляем знаки препинания (опционально)
    text = re.sub(r'[^\w\s]', ' ', text)
    return text

class Matcher:
    def __init__(self):
        self.model = SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2')

    def load_data(self, smeta_path, upd_path, smeta_range=None):
        # --- Загрузка upd.xlsx (без изменений) ---
        self.upd_raw = pd.read_excel(upd_path, header=0) # upd.xlsx читаем как обычно

        # ПРЕДПОЛОЖИМ: Индексы для upd.xlsx
        NAME_INDEX_U = 0   # 'Наименование' - колонка A
        MEASURE_INDEX_U = 1 # 'Ед. изм.' - колонка B
        QTY_INDEX_U = 2     # 'Количество' - колонка C
        PRICE_INDEX_U = 2   # 'Цена' - колонка C

        # Извлекаем данные
        upd_name_series = self.upd_raw.iloc[:, NAME_INDEX_U].fillna('').astype(str)
        upd_measure_series = self.upd_raw.iloc[:, MEASURE_INDEX_U].fillna('').astype(str)

        # Обработка количества и цены
        qty_col = self.upd_raw.iloc[:, QTY_INDEX_U]
        upd_qty_series = pd.to_numeric(qty_col, errors='coerce').fillna(0).astype(float)

        price_col = self.upd_raw.iloc[:, PRICE_INDEX_U]
        upd_price_series = pd.to_numeric(price_col, errors='coerce').fillna(0).astype(float)

        # Объединяем для векторизации
        self.upd_text = (upd_name_series + ' ' + upd_measure_series).tolist()

        # Создаем DataFrame для upd с нужными данными
        self.upd = pd.DataFrame({
            'Наименование': upd_name_series,
            'Ед. изм.': upd_measure_series,
            'Количество': upd_qty_series,
            'Цена': upd_price_series,
            # Рассчитываем среднюю цену (избегаем деления на 0)
            'Средняя цена': np.where(upd_qty_series != 0, upd_price_series / upd_qty_series, 0),
        })

        # --- Загрузка smeta.xlsx с учётом диапазона ---
        # Читаем без заголовков, чтобы работать с индексами
        self.smeta_raw_full = pd.read_excel(smeta_path, header=None)

        # Проверяем и применяем диапазон
        if smeta_range:
            start_idx, end_idx = smeta_range
            # Убедимся, что индексы в пределах размера DataFrame
            # Если конец диапазона больше, чем количество строк, используем все до конца
            actual_end = min(end_idx, len(self.smeta_raw_full) - 1)
            # Извлекаем нужный диапазон строк
            self.smeta_raw = self.smeta_raw_full.iloc[start_idx:actual_end + 1]
            print(f"Обрабатывается диапазон строк: {start_idx + 1} - {actual_end + 1} (0-индекс: {start_idx} - {actual_end})")
        else:
            # Если диапазон не задан, используем весь файл
            self.smeta_raw = self.smeta_raw_full
            print("Обрабатывается весь файл smeta.xlsx")

        # ПРЕДПОЛОЖИМ: Индексы для smeta.xlsx
        NAME_INDEX_S = 2   # 'Наименование' - колонка C
        MEASURE_INDEX_S = 3 # 'Ед. изм.' - колонка D

        # Извлекаем данные по индексу
        smeta_name_series = self.smeta_raw.iloc[:, NAME_INDEX_S].fillna('').astype(str)
        smeta_measure_series = self.smeta_raw.iloc[:, MEASURE_INDEX_S].fillna('').astype(str)


        # Нормализуем тексты
        self.smeta_name_normalized = smeta_name_series.apply(normalize_text)
        self.smeta_measure_normalized = smeta_measure_series.apply(normalize_text)

        # Объединяем для векторизации
        self.smeta_text = (smeta_name_series + ' ' + smeta_measure_series).tolist()

        # Создаем "восстановленный" DataFrame для UI
        self.smeta = pd.DataFrame({
            'Наименование': smeta_name_series,
            'Ед. изм.': smeta_measure_series,
            # Добавьте другие колонки по необходимости
        })

        # Выводим для проверки первые строки
        print("=== Первые строки smeta (после применения диапазона) ===")
        print(self.smeta.head())
        print("\n=== Первые строки upd ===")
        print(self.upd.head())



        # Векторизация
        self.smeta_embeddings = self.model.encode(self.smeta_text)
        self.upd_embeddings = self.model.encode(self.upd_text)

        # Индекс для поиска
        dimension = self.upd_embeddings.shape[1]
        self.index = faiss.IndexFlatIP(dimension)
        faiss.normalize_L2(self.upd_embeddings)
        self.index.add(self.upd_embeddings.astype('float32'))

    def find_matches(self, top_k=5):
        faiss.normalize_L2(self.smeta_embeddings)
        scores, indices = self.index.search(self.smeta_embeddings.astype('float32'), top_k)
        self.matches = []
        for i, (score_row, idx_row) in enumerate(zip(scores, indices)):
            candidates = []
            for s, idx in zip(score_row, idx_row):
                # Получаем всю строку из upd
                upd_row_dict = self.upd.iloc[idx].to_dict()
                candidates.append({
                    'upd_idx': int(idx),
                    'upd_text': self.upd_text[idx],
                    'score': float(s),
                    'upd_row': upd_row_dict
                })
            self.matches.append({
                'smeta_idx': i,
                'smeta_row': self.smeta.iloc[i].to_dict(),
                'candidates': candidates
            })
