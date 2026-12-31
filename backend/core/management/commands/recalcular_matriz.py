from django.core.management.base import BaseCommand

from config import container


class Command(BaseCommand):
    help = "Pone al día la matriz oportunidad / fortaleza del último período (los días sin visita avanzan solos). Pensado para una tarea diaria."

    def handle(self, *args, **options):
        periodo = container.servicio_clasificacion().recalcular_ultimo()
        self.stdout.write(f"Matriz recalculada: {periodo}" if periodo else "La versión vigente no usa la matriz o no hay datos.")
