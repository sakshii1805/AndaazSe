import { CheckCircle2, CircleHelp, Ruler, Soup } from 'lucide-react'
import type { MeasurementCertainty } from '../types'

export const CERTAINTY_META: Record<
  MeasurementCertainty,
  { label: string; classes: string; Icon: typeof Ruler }
> = {
  exact: { label: 'Exact', classes: 'bg-sage-soft text-sage border-sage/30', Icon: CheckCircle2 },
  approximate: { label: 'Approximate', classes: 'bg-saffron-soft text-[#9a5f1d] border-saffron/40', Icon: Ruler },
  traditional: { label: 'Traditional measure', classes: 'bg-terracotta-soft text-terracotta-dark border-terracotta/30', Icon: Soup },
  needs_confirmation: { label: 'Needs confirmation', classes: 'bg-[#fbe9e4] text-[#a23a22] border-[#d9806a]/50', Icon: CircleHelp },
}

export default function CertaintyBadge({ certainty }: { certainty: MeasurementCertainty }) {
  const meta = CERTAINTY_META[certainty] ?? CERTAINTY_META.needs_confirmation
  const { Icon } = meta
  return (
    <span className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-xs font-medium ${meta.classes}`}>
      <Icon size={12} />
      {meta.label}
    </span>
  )
}
