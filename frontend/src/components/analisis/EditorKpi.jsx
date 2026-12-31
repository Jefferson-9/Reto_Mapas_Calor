import { zodResolver } from '@hookform/resolvers/zod'
import { useState } from 'react'
import { useForm } from 'react-hook-form'
import { useToast } from '../../context/ToastContext'
import { analiticaApi } from '../../features/analitica/api'
import { cuerpoKpi, esquemaKpi, fmtKpi, inicialesKpi, motivoLegible } from '../../features/analitica/kpi'
import { aplicarErroresCampos } from '../../features/campo/api'
import { periodoLargo } from '../../utils/format'
import { AreaTexto, AvisoFormulario, Campo, Entrada } from '../campo/Campos'
import { GlassButton } from '../glass/Glass'
import { GlassModal } from '../glass/Overlay'

/** Registra el valor del mes y las metas de un KPI. */
export function EditorKpi({ kpi, anual, periodo, horizonte, alCerrar, alGuardar }) {
  const toast = useToast()
  const [fallo, setFallo] = useState(null)
  const {
    register,
    handleSubmit,
    setError,
    formState: { errors, isSubmitting },
  } = useForm({ resolver: zodResolver(esquemaKpi(kpi)), defaultValues: inicialesKpi(kpi) })
  // En la vista trimestral el crecimiento calculado no es comparable con el que se registra, que es anual
  const comparable = anual || !kpi.crecimiento
  const unidad = kpi.unidad === 'pct' ? '%' : 'puntos'

  const guardar = handleSubmit(async (v) => {
    setFallo(null)
    try {
      await analiticaApi.guardarKpi(kpi.codigo, cuerpoKpi(kpi, periodo, v))
      toast.exito(`KPI ${kpi.codigo} actualizado.`)
      alGuardar()
    } catch (e) {
      if (!aplicarErroresCampos(e, setError, { periodo: '' })) setFallo(e)
    }
  })

  return (
    <GlassModal
      abierto
      alCerrar={alCerrar}
      titulo={`${kpi.codigo} ${kpi.nombre}`}
      descripcion={`Fórmula: ${kpi.formula}`}
      pie={
        <>
          <GlassButton onClick={alCerrar} disabled={isSubmitting}>
            Cancelar
          </GlassButton>
          <GlassButton variante="primario" type="submit" form="form-kpi" cargando={isSubmitting}>
            Guardar
          </GlassButton>
        </>
      }
    >
      <form id="form-kpi" onSubmit={guardar} noValidate className="flex flex-col gap-4">
        {fallo && <AvisoFormulario error={fallo} />}
        <Campo
          id="kpi-valor"
          etiqueta={`Valor de ${periodoLargo(periodo)} (${unidad})`}
          opcional
          error={errors.valor?.message}
          ayuda={
            comparable && kpi.calculado !== null
              ? `Calculado con los archivos: ${fmtKpi(kpi)(kpi.calculado)}. Si registra un valor, se usará el suyo.`
              : `${comparable ? motivoLegible(kpi.motivo) : ''} ${kpi.crecimiento ? 'Registre el crecimiento frente al mismo mes del año anterior.' : ''}`.trim()
          }
        >
          <Entrada id="kpi-valor" inputMode="decimal" autoComplete="off" data-autofocus error={errors.valor} ayuda {...register('valor')} />
        </Campo>
        <Campo id="kpi-nota" etiqueta="Fuente o nota" opcional error={errors.nota?.message}>
          <AreaTexto id="kpi-nota" rows={2} error={errors.nota} {...register('nota')} />
        </Campo>
        <fieldset>
          <legend className="text-sm font-bold text-ink">Metas ({unidad})</legend>
          <p className="mt-0.5 mb-3 text-xs text-muted">{kpi.sentido === 'menor' ? 'Se cumple cuando el valor es igual o menor.' : 'Se cumple cuando el valor es igual o mayor.'} Deje vacío lo que no esté definido.</p>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-3">
            {horizonte.map((h, i) => (
              <Campo key={h.etiqueta} id={`kpi-meta-${i}`} etiqueta={h.trimestre ? h.etiqueta : `Año ${h.anio}`} error={errors.metas?.[i]?.message}>
                <Entrada id={`kpi-meta-${i}`} inputMode="decimal" autoComplete="off" error={errors.metas?.[i]} {...register(`metas.${i}`)} />
              </Campo>
            ))}
          </div>
        </fieldset>
      </form>
    </GlassModal>
  )
}
