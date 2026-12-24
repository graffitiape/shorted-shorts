import { useId } from "react"

import { editorialStyles, type EditorialStyle } from "../lib/editorialStyle"

type Props = {
  value: EditorialStyle
  onChange: (style: EditorialStyle) => void
  disabled?: boolean
  compact?: boolean
}

export function EditorialStyleSelect({ value, onChange, disabled, compact }: Props) {
  const id = useId()
  return (
    <div className="flex min-w-0 flex-wrap items-center gap-x-3 gap-y-1.5">
      <label htmlFor={id} className="text-sm font-semibold">Editorial style</label>
      <select id={id} aria-describedby={id + "-hint"} disabled={disabled} value={value}
        className="field w-auto max-w-full rounded-lg py-1.5 disabled:opacity-60"
        onChange={event => onChange(event.target.value as EditorialStyle)}>
        {Object.entries(editorialStyles).map(([key, { label }]) =>
          <option key={key} value={key}>{label}</option>)}
      </select>
      <span id={id + "-hint"} className={compact ? "sr-only" : "text-xs leading-5 text-slate-600"}>
        {editorialStyles[value].hint}
      </span>
    </div>
  )
}
