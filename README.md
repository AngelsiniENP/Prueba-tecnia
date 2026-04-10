# 📅 ShiftPlanner — Sistema de Planificación de Turnos con CP-SAT

Sistema de asignación óptima de turnos mensuales para un punto de venta, desarrollado con **Google OR-Tools (CP-SAT)**, **Flask** y **Pandas**. Resuelve el problema de distribución de turnos aplicando Programación por Restricciones, garantizando cobertura total, rotación semanal y reglas de negocio configurables.

---

## Tabla de Contenidos

1. [Descripción del Proyecto](#descripción-del-proyecto)
2. [Requisitos Previos](#requisitos-previos)
3. [Instalación](#instalación)
4. [Ejecución](#ejecución)
5. [Modelo de Optimización (CP-SAT)](#modelo-de-optimización-cp-sat)
6. [Estructura del Proyecto](#estructura-del-proyecto)
7. [Guía de Uso de la Interfaz](#guía-de-uso-de-la-interfaz)

---

## Descripción del Proyecto

Un punto de venta cuenta con **3 asesores** y **3 turnos** disponibles: `Apertura`, `Intermedio` y `Cierre`. El sistema genera automáticamente la planificación de turnos para un mes completo, cumpliendo con las siguientes reglas de negocio:

- Cada asesor recibe **exactamente un turno por día**.
- Los **3 turnos deben estar cubiertos** todos los días (cobertura total).
- El turno de un asesor es **constante durante toda la semana**.
- Existe **rotación semanal obligatoria**: el turno debe cambiar de una semana a la siguiente.
- No se generan turnos en **domingos ni festivos** (festivos colombianos incluidos).
- **Condición especial configurable**: una asesora específica puede fijarse permanentemente en el turno de Apertura durante todo el mes, mientras los demás continúan rotando.

---

## Requisitos Previos

| Herramienta | Versión mínima |
|---|---|
| Python | 3.10+ |
| Flask | 3.1.3 |
| Google OR-Tools | 9.15+ |
| Pandas | 2.2+ |

> Asegúrate de tener `pip` y acceso a internet para descargar las dependencias.

---

## Instalación

### 1. Clonar el repositorio

```bash
git clone https://github.com/tu-usuario/prueba-tecnica.git
cd prueba-tecnica
```

### 2. Crear y activar un entorno virtual

**Windows:**
```bash
python -m venv .venv
.venv\Scripts\activate
```

**macOS / Linux:**
```bash
python -m venv .venv
source .venv/bin/activate
```

### 3. Instalar las dependencias

```bash
pip install -r requirements.txt
```

El archivo `requirements.txt` incluye:

```
Flask>=3.1.3
ortools>=9.15.6755
pandas>=2.2.3
```

---

## Ejecución

```bash
python app.py
```

El servidor de Flask se iniciará en modo debug. Abre tu navegador y visita:

```
http://127.0.0.1:5000
```

---

## Modelo de Optimización (CP-SAT)

El núcleo del sistema utiliza el solver **CP-SAT** de Google OR-Tools, que es un motor de Programación por Restricciones capaz de encontrar soluciones factibles u óptimas para problemas combinatoriales.

### Variables de Decisión

Se define una variable entera por cada par `(semana, asesor)`:

```
x[w, a] ∈ { 0, 1, 2 }
```

Donde:
- `w` = índice de la semana (0, 1, 2, ...)
- `a` = índice del asesor (0 = Ana García, 1 = Carlos López, 2 = María Rodríguez)
- Dominio del valor: `0` = Apertura · `1` = Intermedio · `2` = Cierre

Como el turno es **constante dentro de cada semana**, basta con una sola variable por (semana, asesor), en lugar de una por (día, asesor). Esto reduce drásticamente el espacio de búsqueda.

### Restricciones del Modelo

#### R1 — Cobertura total (AllDifferent)

En cada semana, los tres asesores deben tener turnos distintos entre sí. Dado que el número de asesores es igual al número de turnos, la restricción `AllDifferent` garantiza automáticamente que los tres turnos queden cubiertos cada semana sin necesidad de restricciones adicionales.

```
AllDifferent( x[w,0], x[w,1], x[w,2] )   ∀ semana w
```

#### R2 — Rotación semanal obligatoria

El turno de cada asesor debe ser diferente al que tuvo la semana anterior. Esto fuerza la rotación semana a semana.

```
x[w, a] ≠ x[w+1, a]   ∀ asesor a (no fijo), ∀ semana w
```

#### R3 — Asesora fija en Apertura (condicional)

Cuando se activa la restricción especial, la asesora designada (por defecto **Ana García**) queda fijada al turno de Apertura durante todo el mes. La restricción de rotación (R2) **se omite solo para ella**, ya que no tiene sentido exigirle cambio cuando su turno es constante por diseño.

```
x[w, a_fija] = 0 (Apertura)   ∀ semana w
```

Los demás asesores continúan rotando entre los turnos restantes (Intermedio y Cierre), alternando cada semana.

#### Calendario laboral

Antes de construir el modelo, se genera el calendario del mes excluyendo:
- **Domingos** (`weekday() == 6`)
- **Festivos colombianos** definidos según la Ley 51 de 1983

Los días laborales se agrupan por **semana ISO** para aplicar las restricciones semanales correctamente.

### Flujo de resolución

```
_build_calendar()   →   _create_variables()   →   _add_constraints()   →   _solve_model()   →   _extract_solution()
```

El solver retorna el estado `OPTIMAL` o `FEASIBLE`. Si no existe solución factible, se lanza una excepción descriptiva.

---

## Estructura del Proyecto

```
prueba-tecnica/
│
├── app.py                  # Aplicación Flask: rutas GET / y POST /planificar
├── planner.py              # Clase ShiftPlanner: motor de optimización CP-SAT
├── requirements.txt        # Dependencias del proyecto
├── README.md               # Este archivo
│
├── templates/
│   └── index.html          # Plantilla HTML (Jinja2) con la interfaz web
│
└── static/
    └── css/
        └── styles.css      # Hoja de estilos (dark glassmorphism theme)
```

### Descripción de archivos clave

| Archivo | Responsabilidad |
|---|---|
| `planner.py` | Define la clase `ShiftPlanner`. Encapsula todo el pipeline: calendario → variables → restricciones → solver → DataFrame. |
| `app.py` | Inicializa Flask. La ruta `GET /` renderiza el formulario; `POST /planificar` invoca el solver y devuelve la tabla de resultados. |
| `templates/index.html` | Interfaz web con formulario de configuración (año, mes, restricción fija) y tabla de resultados. |
| `static/css/styles.css` | Estilos del frontend con diseño oscuro tipo glassmorphism. |

---

## Guía de Uso de la Interfaz

### Paso 1 — Acceder a la aplicación

Con el servidor corriendo, abre `http://127.0.0.1:5000` en tu navegador.

### Paso 2 — Configurar la planificación

Verás un formulario con tres campos:

| Campo | Descripción |
|---|---|
| **Año** | El año para el que deseas generar la planificación (2024–2030). |
| **Mes** | El mes del año (Enero a Diciembre). |
| **Restricción de Asesora Fija** | Toggle (interruptor). Si está activado, **Ana García** quedará asignada al turno de Apertura durante todo el mes. Los demás asesores rotarán entre los turnos restantes. |

### Paso 3 — Generar la planificación

Haz clic en el botón **"🚀 Generar Planificación Óptima"**. El solver CP-SAT procesará el modelo y, en segundos, mostrará en la misma página:

- **Tarjetas de resumen**: mes planificado, total de días laborales, número de semanas y estado de la restricción fija.
- **Tabla detallada**: una fila por cada día laboral del mes, con el turno asignado a cada asesor. Las columnas son: `Semana`, `Fecha`, `Día`, y una columna por cada asesor.

### Resultado esperado (con restricción fija activa)

| Semana | Fecha | Día | Ana García | Carlos López | María Rodríguez |
|---|---|---|---|---|---|
| Semana 1 | 2026-04-01 | Miércoles | Apertura | Intermedio | Cierre |
| Semana 2 | 2026-04-06 | Lunes | Apertura | Cierre | Intermedio |
| Semana 3 | 2026-04-13 | Lunes | Apertura | Intermedio | Cierre |
| ... | ... | ... | ... | ... | ... |

> Ana García permanece siempre en Apertura; Carlos y María alternan entre Intermedio y Cierre cada semana.

---

*Desarrollado como solución técnica para prueba de Investigación de Operaciones — Abril 2026.*
