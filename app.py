"""
app.py - Aplicación Flask para la planificación de turnos.

Este módulo implementa la capa de presentación web que permite al usuario
ejecutar el modelo de optimización de turnos y visualizar los resultados
en una interfaz HTML renderizada con Flask.

Rutas:
    GET  /          → Página de bienvenida con formulario de configuración.
    POST /planificar → Ejecuta el modelo y muestra la tabla de resultados.

Autor: Solución técnica - Prueba Técnica
Fecha: Abril 2026
"""

from datetime import date

from flask import Flask, render_template, request

from planner import ShiftPlanner

# ---------------------------------------------------------------------------
# Inicialización de la aplicación Flask
# ---------------------------------------------------------------------------
app = Flask(__name__)


@app.route("/", methods=["GET"])
def index():
    """
    Renderiza la página de inicio con el formulario de configuración.

    Returns:
        str: HTML renderizado de la plantilla index.html.
    """
    try:
        current_year = date.today().year
        current_month = date.today().month
        return render_template(
            "index.html",
            current_year=current_year,
            current_month=current_month,
        )
    except Exception as exc:
        return render_template(
            "index.html",
            error=f"Error al cargar la página: {exc}",
        )


@app.route("/planificar", methods=["POST"])
def planificar():
    """
    Recibe los parámetros del formulario, ejecuta el solver CP-SAT
    y renderiza la tabla de resultados.

    Form Parameters:
        year (int): Año de planificación.
        month (int): Mes de planificación (1-12).
        restriccion_fija (str): "on" si la restricción de asesora fija está activa.

    Returns:
        str: HTML renderizado con la tabla de resultados o mensaje de error.
    """
    try:
        # Extraer parámetros del formulario con validación
        year = int(request.form.get("year", date.today().year))
        month = int(request.form.get("month", date.today().month))
        restriccion_fija = request.form.get("restriccion_fija") == "on"

        # Validar rango del año
        if year < 2024 or year > 2030:
            raise ValueError(
                f"El año debe estar entre 2024 y 2030. Recibido: {year}"
            )

        # Instanciar y resolver
        planner = ShiftPlanner(
            year=year,
            month=month,
            restriccion_fija=restriccion_fija,
        )
        df = planner.solve()
        summary = planner.get_summary()

        # Convertir DataFrame a HTML con clases CSS para estilizado
        table_html = df.to_html(
            index=False,
            classes="schedule-table",
            border=0,
            escape=False,
        )

        return render_template(
            "index.html",
            table_html=table_html,
            summary=summary,
            current_year=year,
            current_month=month,
            restriccion_fija=restriccion_fija,
        )

    except ValueError as ve:
        return render_template(
            "index.html",
            error=f"Error de validación: {ve}",
            current_year=date.today().year,
            current_month=date.today().month,
        )
    except RuntimeError as re:
        return render_template(
            "index.html",
            error=f"Error en el modelo: {re}",
            current_year=date.today().year,
            current_month=date.today().month,
        )
    except Exception as exc:
        return render_template(
            "index.html",
            error=f"Error inesperado: {exc}",
            current_year=date.today().year,
            current_month=date.today().month,
        )


# ---------------------------------------------------------------------------
# Punto de entrada
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)
