import { useId } from "react"

type Props = {
  value: string
  onChange: (value: string) => void
  disabled: boolean
}

export function ClipPrompt({ value, onChange, disabled }: Props) {
  const id = useId()
  return (
    <div className="min-w-0">
      <div className="mb-2 flex items-baseline justify-between gap-2">
        <label htmlFor={id} className="text-sm font-semibold">Clip prompt <span className="font-normal text-slate-500">(optional)</span></label>
        <span className="text-xs tabular-nums text-slate-500">{value.length}/2000</span>
      </div>
      <textarea
        id={id}
        className="field block resize-y leading-5 disabled:opacity-60"
        rows={3}
        maxLength={2000}
        value={value}
        onChange={event => onChange(event.target.value)}
        disabled={disabled}
        placeholder="Find the moments when the guest explains why rents went up. Skip the introduction."
        aria-describedby={id + "-hint"}
      />
      <p id={id + "-hint"} className="mt-1.5 text-xs leading-5 text-slate-500">
        Describe topics, speakers, or moments to include or skip. Leave blank for general suggestions.
      </p>
    </div>
  )
}
