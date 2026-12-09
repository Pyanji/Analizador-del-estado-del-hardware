import re
from config import DEBUG


def sanitize(text: str) -> str:
    """
    Normaliza un texto para comparaciones.
    """

    if text is None:
        return ""

    text = str(text)

    text = (
        text.replace("\ufeff", "")
            .replace("\x00", "")
            .replace("\t", " ")
    )

    return re.sub(r"\s+", " ", text).strip().lower()


def build_column_index(columns) -> dict[str, list[dict]]:
    """
    Agrupa columnas con el mismo nombre lógico.
    """

    index = {}

    for position, column in enumerate(columns):

        normalized = sanitize(column)
        normalized = re.sub(r"_\d+$", "", normalized)

        index.setdefault(normalized, []).append({
            "column": column,
            "position": position
        })

    if DEBUG:

        print("\n=== CLAVES DUPLICADAS ===")

        found = False

        for key, value in index.items():
            if len(value) > 1:
                found = True
                print(f"{len(value):2d} -> {key}")

        if not found:
            print("Ninguna")

        if "temperatura del disco [°c]" in index:
            print("\nEntradas de 'temperatura del disco [°c]':")
            for c in index["temperatura del disco [°c]"]:
                print(c)

    return index


# ==========================================================
# Reglas de resolución de sensores ambiguos
# ==========================================================

RESOLUTION_RULES = {
    "cpu_temp": {
        "prefer": [
            "máximo de núcleo",
            "desaceleración térmica del núcleo",
            "núcleos ia de cpu",
            "core max",
            "core thermal throttling",
            "cpu ia cores",
        ],
        "avoid": [
            "pch",
            "pciex16",
            "vrm",
            "sistema",
            "system1",
        ],
    },
    "ssd_temp": {
        "prefer": [
            "vida restante",
            "drive remaining life",
            "drive available spare",
            "escrituras totales del host",
            "lecturas totales del host",
            "total host writes",
            "total host reads",
        ],
        "avoid": [
            "actividad de lectura",
            "actividad de escritura",
            "actividad total",
            "tasa de lecturas",
            "tasa de escrituras",
            "leer total",
            "escribe total",
            "read activity",
            "write activity",
            "total activity",
            "read rate",
            "write rate",
            "read total",
            "write total",
        ],
    },
}


class SensorResolver:

    def __init__(self, columns, column_index):

        self.columns = columns
        self.column_index = column_index
        self.selected = {}
        self.ambiguous = {}

    def _choose_candidate(self, metric_name, candidates):

        if len(candidates) == 1:
            return candidates[0]

        rules = RESOLUTION_RULES.get(metric_name)

        if rules is None:
            return None

        scored = []

        for candidate in candidates:

            context = self._get_context(candidate["position"])

            score = 0

            for word in rules["prefer"]:
                if any(word in item for item in context):
                    score += 1

            for word in rules["avoid"]:
                if any(word in item for item in context):
                    score -= 1

            if DEBUG:
                print(
                    f"[DEBUG] #{candidate['position']} "
                    f"score={score} "
                    f"contexto={context}"
                )

            scored.append((score, candidate))

        best_score = max(score for score, _ in scored)
        best = [candidate for score, candidate in scored if score == best_score]
        return best[0] if len(best) == 1 else None

    def _get_context(self, position, radius=5):

        start = max(0, position - radius)
        end = min(len(self.columns), position + radius + 1)

        return [
            sanitize(col)
            for col in self.columns[start:end]
        ]

    def _select_sensor(self, metric_name, sensor, match_type):

        self.selected[metric_name] = {
            "column": sensor["column"],
            "position": sensor["position"],
            "match": match_type
        }

        return sensor

    def _resolve_candidates(self, metric_name, candidates, match_type):
        """
        Resuelve una lista de candidatos y devuelve el sensor seleccionado.
        """

        if len(candidates) == 1:
            return self._select_sensor(
                metric_name,
                candidates[0],
                match_type
            )

        selected = self._choose_candidate(metric_name, candidates)

        if selected:
            return self._select_sensor(
                metric_name,
                selected,
                match_type
            )

        self.ambiguous[metric_name] = [
            {"column": item["column"], "position": item["position"]}
            for item in candidates
        ]
        return None

    def resolve(self, metric_name, aliases):
        """
        Devuelve el sensor asociado a una métrica.
        Primero intenta coincidencia exacta y, si no existe,
        realiza una búsqueda parcial.
        """

        # Normalizar una única vez
        aliases = [sanitize(alias) for alias in aliases]

        # Coincidencia exacta
        for alias in aliases:

            if alias in self.column_index:

                candidates = self.column_index[alias]

                if DEBUG and len(candidates) > 1:
                    print(f"[DEBUG] Coincidencia exacta múltiple para '{alias}'")
                    for c in candidates:
                        print(f"    #{c['position']}: {c['column']}")

                return self._resolve_candidates(
                    metric_name,
                    candidates,
                    "exact"
                )

        # Coincidencia parcial
        for alias in aliases:
            candidates_by_position = {}
            for sensor_name, candidates in self.column_index.items():
                if alias in sensor_name:
                    for candidate in candidates:
                        candidates_by_position[candidate["position"]] = candidate

            if candidates_by_position:
                candidates = list(candidates_by_position.values())
                if DEBUG and len(candidates) > 1:
                    print(
                        f"[DEBUG] '{metric_name}' tiene "
                        f"{len(candidates)} candidatos parciales:"
                    )
                    for candidate in candidates:
                        print(
                            f"    #{candidate['position']}: "
                            f"{candidate['column']}"
                        )
                return self._resolve_candidates(metric_name, candidates, "partial")

    def get_series(self, df, metric_name, aliases):

        sensor = self.resolve(metric_name, aliases)

        if sensor is None:
            return None

        return df.iloc[:, sensor["position"]]

    def dump_selected(self):

        print("\n[*] Sensores seleccionados")
        print("-" * 60)

        for metric, sensor in self.selected.items():

            print(
                f"{metric:<12} -> "
                f"{sensor['column']} "
                f"({sensor['match']})"
            )

    def get_selected(self):
        """Devuelve los sensores seleccionados."""
        return self.selected

    def get_ambiguous(self):
        """Devuelve candidatos que no pudieron resolverse con seguridad."""
        return self.ambiguous

        print("-" * 60)
