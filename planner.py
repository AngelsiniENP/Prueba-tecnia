"""
planner.py - Módulo de Planificación de Turnos con Programación por Restricciones (CP-SAT).

Este módulo contiene la clase ShiftPlanner, que utiliza Google OR-Tools (CP-SAT)
para resolver el problema de asignación óptima de turnos mensuales para un punto
de venta con 3 asesores y 3 turnos (Apertura, Intermedio, Cierre).

Restricciones del modelo:
    - Cada asesor recibe exactamente un turno por día.
    - Cobertura total: todos los turnos deben estar cubiertos cada día.
    - El turno de un asesor es constante durante toda la semana.
    - Rotación semanal obligatoria: el turno debe cambiar de una semana a otra.
    - Domingos y festivos son excluidos de la planificación.
    - (Opcional) Una asesora específica puede fijarse al turno de Apertura.

Autor: Solución técnica - Prueba Técnica
Fecha: Abril 2026
"""

import calendar
from datetime import date, timedelta
from typing import List, Dict, Optional, Tuple

import pandas as pd
from ortools.sat.python import cp_model


# ---------------------------------------------------------------------------
# Constantes del dominio
# ---------------------------------------------------------------------------
TURNOS: List[str] = ["Apertura", "Intermedio", "Cierre"]
ASESORES_DEFAULT: List[str] = ["Ana García", "Carlos López", "María Rodríguez"]

# Festivos colombianos 2026 (Ley 51 de 1983 – se trasladan al lunes cuando aplica)
# Se incluyen los más relevantes; ampliar según necesidad.
FESTIVOS_COLOMBIA_2026: List[date] = [
    date(2026, 1, 1),   # Año Nuevo
    date(2026, 1, 12),  # Día de los Reyes Magos (trasladado)
    date(2026, 3, 23),  # Día de San José (trasladado)
    date(2026, 4, 2),   # Jueves Santo
    date(2026, 4, 3),   # Viernes Santo
    date(2026, 5, 1),   # Día del Trabajo
    date(2026, 5, 18),  # Ascensión del Señor (trasladado)
    date(2026, 6, 8),   # Corpus Christi (trasladado)
    date(2026, 6, 15),  # Sagrado Corazón (trasladado)
    date(2026, 6, 29),  # San Pedro y San Pablo (trasladado)
    date(2026, 7, 20),  # Día de la Independencia
    date(2026, 8, 7),   # Batalla de Boyacá
    date(2026, 8, 17),  # Asunción de la Virgen (trasladado)
    date(2026, 10, 12), # Día de la Raza (trasladado)
    date(2026, 11, 2),  # Todos los Santos (trasladado)
    date(2026, 11, 16), # Independencia de Cartagena (trasladado)
    date(2026, 12, 8),  # Inmaculada Concepción
    date(2026, 12, 25), # Navidad
]


class ShiftPlanner:
    """
    Planificador de turnos mensuales usando Programación por Restricciones (CP-SAT).

    Attributes:
        year (int): Año de planificación.
        month (int): Mes de planificación (1-12).
        asesores (List[str]): Lista de nombres de los asesores.
        turnos (List[str]): Lista de turnos disponibles.
        festivos (List[date]): Días festivos a excluir.
        restriccion_fija (bool): Si True, la primera asesora se fija en Apertura.
        asesora_fija (str): Nombre de la asesora con turno fijo.
        _model (cp_model.CpModel): Modelo CP-SAT interno.
        _solver (cp_model.CpSolver): Solver CP-SAT interno.
        _solution_df (Optional[pd.DataFrame]): DataFrame con la solución encontrada.

    Example:
        >>> planner = ShiftPlanner(year=2026, month=4, restriccion_fija=True)
        >>> df = planner.solve()
        >>> print(df)
    """

    def __init__(
        self,
        year: int,
        month: int,
        asesores: Optional[List[str]] = None,
        turnos: Optional[List[str]] = None,
        festivos: Optional[List[date]] = None,
        restriccion_fija: bool = False,
        asesora_fija: Optional[str] = None,
    ) -> None:
        """
        Inicializa el planificador de turnos.

        Args:
            year: Año de la planificación.
            month: Mes de la planificación (1-12).
            asesores: Lista de nombres de asesores. Por defecto usa ASESORES_DEFAULT.
            turnos: Lista de turnos. Por defecto ["Apertura", "Intermedio", "Cierre"].
            festivos: Lista de fechas festivas. Por defecto usa FESTIVOS_COLOMBIA_2026.
            restriccion_fija: Activa/desactiva la restricción de asesora fija en Apertura.
            asesora_fija: Nombre de la asesora con turno fijo. Si es None y
                          restriccion_fija es True, se usa la primera asesora de la lista.

        Raises:
            ValueError: Si el mes no está en [1, 12] o la cantidad de asesores
                        no coincide con la de turnos.
        """
        # ---- Validaciones ----
        if not (1 <= month <= 12):
            raise ValueError(f"El mes debe estar entre 1 y 12. Recibido: {month}")

        self.asesores: List[str] = asesores if asesores else list(ASESORES_DEFAULT)
        self.turnos: List[str] = turnos if turnos else list(TURNOS)

        if len(self.asesores) != len(self.turnos):
            raise ValueError(
                f"La cantidad de asesores ({len(self.asesores)}) debe ser igual "
                f"a la cantidad de turnos ({len(self.turnos)})."
            )

        self.year: int = year
        self.month: int = month
        self.festivos: List[date] = festivos if festivos is not None else list(FESTIVOS_COLOMBIA_2026)
        self.restriccion_fija: bool = restriccion_fija

        # Si no se indica asesora fija, se toma la primera de la lista
        if restriccion_fija:
            self.asesora_fija: str = asesora_fija if asesora_fija else self.asesores[0]
            if self.asesora_fija not in self.asesores:
                raise ValueError(
                    f"La asesora fija '{self.asesora_fija}' no se encuentra en la "
                    f"lista de asesores: {self.asesores}"
                )
        else:
            self.asesora_fija = ""

        # Estado interno
        self._model: cp_model.CpModel = cp_model.CpModel()
        self._solver: cp_model.CpSolver = cp_model.CpSolver()
        self._solution_df: Optional[pd.DataFrame] = None
        self._variables: Dict[Tuple[int, int], cp_model.IntVar] = {}

        # Estructuras derivadas
        self._dias_laborales: List[date] = []
        self._semanas: List[List[date]] = []

    # ------------------------------------------------------------------
    # Métodos privados — construcción del calendario
    # ------------------------------------------------------------------

    def _build_calendar(self) -> None:
        """
        Construye el calendario laboral del mes, excluyendo domingos y festivos.
        Agrupa los días laborales en semanas ISO.

        Raises:
            RuntimeError: Si no hay días laborales en el mes seleccionado.
        """
        try:
            _, num_days = calendar.monthrange(self.year, self.month)
            festivos_set = set(self.festivos)

            self._dias_laborales = []
            for day in range(1, num_days + 1):
                current_date = date(self.year, self.month, day)
                # Excluir domingos (weekday() == 6) y festivos
                if current_date.weekday() != 6 and current_date not in festivos_set:
                    self._dias_laborales.append(current_date)

            if not self._dias_laborales:
                raise RuntimeError(
                    f"No hay días laborales en {self.year}-{self.month:02d}."
                )

            # Agrupar por semana ISO
            weeks_dict: Dict[int, List[date]] = {}
            for d in self._dias_laborales:
                iso_week = d.isocalendar()[1]
                weeks_dict.setdefault(iso_week, []).append(d)

            # Ordenar semanas cronológicamente
            self._semanas = [weeks_dict[k] for k in sorted(weeks_dict.keys())]

        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(
                f"Error al construir el calendario: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    # Métodos privados — variables y restricciones del modelo CP-SAT
    # ------------------------------------------------------------------

    def _create_variables(self) -> None:
        """
        Crea las variables de decisión del modelo.

        Para cada semana w y cada asesor a se crea una variable entera
        x[w, a] ∈ {0, 1, ..., |turnos|-1} que indica el turno asignado
        a ese asesor en esa semana. Como el turno es constante durante
        toda la semana, basta una variable por (semana, asesor).
        """
        try:
            num_turnos = len(self.turnos)
            for w in range(len(self._semanas)):
                for a in range(len(self.asesores)):
                    self._variables[(w, a)] = self._model.new_int_var(
                        0, num_turnos - 1,
                        f"turno_sem{w}_asesor{a}"
                    )
        except Exception as exc:
            raise RuntimeError(
                f"Error al crear variables del modelo: {exc}"
            ) from exc

    def _add_constraints(self) -> None:
        """
        Agrega todas las restricciones al modelo CP-SAT.

        Restricciones implementadas:
            1. Cobertura total (AllDifferent): en cada semana, todos los
               asesores tienen turnos distintos, lo que garantiza cobertura.
            2. Rotación semanal: el turno de un asesor en la semana w+1
               debe ser diferente al de la semana w.
            3. (Opcional) Asesora fija: una asesora tiene el turno de
               Apertura (índice 0) todas las semanas.
        """
        try:
            num_semanas = len(self._semanas)
            num_asesores = len(self.asesores)
            indice_apertura = self.turnos.index("Apertura")

            # ----- Restricción 1: Cobertura total por semana -----
            # En cada semana, todos los asesores deben tener turnos distintos.
            # Como |asesores| == |turnos|, AllDifferent garantiza cobertura total.
            for w in range(num_semanas):
                week_vars = [self._variables[(w, a)] for a in range(num_asesores)]
                self._model.add_all_different(week_vars)

            # ----- Restricción 3: Asesora fija en Apertura (condicional) -----
            # Se define antes de la rotación para conocer quién está fija.
            idx_asesora_fija: int = -1
            if self.restriccion_fija and self.asesora_fija:
                idx_asesora_fija = self.asesores.index(self.asesora_fija)
                for w in range(num_semanas):
                    self._model.add(
                        self._variables[(w, idx_asesora_fija)] == indice_apertura
                    )

            # ----- Restricción 2: Rotación semanal -----
            # El turno de cada asesor debe cambiar entre semanas consecutivas.
            # Se excluye a la asesora fija ya que su turno es constante por diseño.
            for a in range(num_asesores):
                if a == idx_asesora_fija:
                    continue  # La asesora fija no rota
                for w in range(num_semanas - 1):
                    self._model.add(
                        self._variables[(w, a)] != self._variables[(w + 1, a)]
                    )

        except ValueError as ve:
            raise RuntimeError(
                f"Error de configuración en las restricciones: {ve}"
            ) from ve
        except Exception as exc:
            raise RuntimeError(
                f"Error al agregar restricciones al modelo: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    # Métodos privados — resolución y extracción de resultados
    # ------------------------------------------------------------------

    def _solve_model(self) -> None:
        """
        Ejecuta el solver CP-SAT sobre el modelo construido.

        Raises:
            RuntimeError: Si el solver no encuentra una solución factible.
        """
        try:
            status = self._solver.solve(self._model)

            if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
                status_name = self._solver.status_name(status)
                raise RuntimeError(
                    f"El solver no encontró solución factible. "
                    f"Estado: {status_name}"
                )

        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(
                f"Error durante la resolución del modelo: {exc}"
            ) from exc

    def _extract_solution(self) -> pd.DataFrame:
        """
        Extrae los valores de la solución y los organiza en un DataFrame
        de Pandas con estructura clara y legible.

        Returns:
            pd.DataFrame: DataFrame con las siguientes columnas:
                - Semana: Número ordinal de la semana (Semana 1, Semana 2, ...).
                - Fecha: Fecha del día laboral (YYYY-MM-DD).
                - Día: Nombre del día en español.
                - <Nombre Asesor 1>: Turno asignado al asesor 1.
                - <Nombre Asesor 2>: Turno asignado al asesor 2.
                - <Nombre Asesor 3>: Turno asignado al asesor 3.

        Raises:
            RuntimeError: Si ocurre un error al extraer la solución.
        """
        try:
            dias_es = {
                0: "Lunes",
                1: "Martes",
                2: "Miércoles",
                3: "Jueves",
                4: "Viernes",
                5: "Sábado",
                6: "Domingo",
            }

            rows: List[Dict] = []
            for w, week_days in enumerate(self._semanas):
                for d in week_days:
                    row: Dict = {
                        "Semana": f"Semana {w + 1}",
                        "Fecha": d.strftime("%Y-%m-%d"),
                        "Día": dias_es.get(d.weekday(), ""),
                    }
                    for a, asesor_name in enumerate(self.asesores):
                        turno_idx = self._solver.value(self._variables[(w, a)])
                        row[asesor_name] = self.turnos[turno_idx]
                    rows.append(row)

            df = pd.DataFrame(rows)
            return df

        except Exception as exc:
            raise RuntimeError(
                f"Error al extraer la solución del modelo: {exc}"
            ) from exc

    # ------------------------------------------------------------------
    # Método público — punto de entrada principal
    # ------------------------------------------------------------------

    def solve(self) -> pd.DataFrame:
        """
        Ejecuta el pipeline completo de planificación:
            1. Construcción del calendario laboral.
            2. Creación de variables de decisión.
            3. Definición de restricciones.
            4. Resolución del modelo.
            5. Extracción de la solución como DataFrame.

        Returns:
            pd.DataFrame: Tabla con la asignación de turnos para todo el mes.

        Raises:
            RuntimeError: Si cualquier etapa del pipeline falla.
        """
        try:
            # Reiniciar modelo por si se reutiliza la instancia
            self._model = cp_model.CpModel()
            self._solver = cp_model.CpSolver()
            self._variables = {}

            # Pipeline de resolución
            self._build_calendar()
            self._create_variables()
            self._add_constraints()
            self._solve_model()
            self._solution_df = self._extract_solution()

            return self._solution_df

        except (ValueError, RuntimeError):
            raise
        except Exception as exc:
            raise RuntimeError(
                f"Error inesperado en el pipeline de planificación: {exc}"
            ) from exc

    def get_summary(self) -> Dict[str, object]:
        """
        Retorna un resumen de la planificación generada.

        Returns:
            dict: Diccionario con metadatos de la solución:
                - year (int): Año planificado.
                - month (int): Mes planificado.
                - month_name (str): Nombre del mes en español.
                - total_working_days (int): Total de días laborales.
                - total_weeks (int): Total de semanas con días laborales.
                - restriccion_fija (bool): Si la restricción fija está activa.
                - asesora_fija (str): Nombre de la asesora con turno fijo.
                - asesores (List[str]): Lista de asesores.
                - turnos (List[str]): Lista de turnos.

        Raises:
            RuntimeError: Si se invoca antes de resolver el modelo.
        """
        meses_es = {
            1: "Enero", 2: "Febrero", 3: "Marzo", 4: "Abril",
            5: "Mayo", 6: "Junio", 7: "Julio", 8: "Agosto",
            9: "Septiembre", 10: "Octubre", 11: "Noviembre", 12: "Diciembre",
        }

        try:
            if self._solution_df is None:
                raise RuntimeError(
                    "No hay solución disponible. Ejecute solve() primero."
                )

            return {
                "year": self.year,
                "month": self.month,
                "month_name": meses_es.get(self.month, ""),
                "total_working_days": len(self._dias_laborales),
                "total_weeks": len(self._semanas),
                "restriccion_fija": self.restriccion_fija,
                "asesora_fija": self.asesora_fija if self.restriccion_fija else "N/A",
                "asesores": self.asesores,
                "turnos": self.turnos,
            }

        except RuntimeError:
            raise
        except Exception as exc:
            raise RuntimeError(
                f"Error al generar el resumen: {exc}"
            ) from exc
