import { cva, type VariantProps } from "class-variance-authority"
import type { ButtonHTMLAttributes } from "react"

import { cn } from "../../lib/utils"

const buttonVariants = cva(
  "inline-flex items-center justify-center gap-2 rounded-xl text-sm font-semibold transition focus-visible:outline-none focus-visible:ring-4 disabled:pointer-events-none disabled:opacity-50",
  {
    variants: {
      variant: {
        primary: "bg-coral px-4 py-2.5 text-white shadow-sm hover:bg-[#d94f27] focus-visible:ring-coral/20",
        secondary: "border border-slate-200 bg-white px-4 py-2.5 text-ink hover:bg-slate-50 focus-visible:ring-slate-200",
        ghost: "px-3 py-2 text-slate-600 hover:bg-slate-100 hover:text-ink focus-visible:ring-slate-200",
        danger: "bg-red-600 px-4 py-2.5 text-white hover:bg-red-700 focus-visible:ring-red-200",
      },
      size: {
        default: "h-10",
        sm: "h-8 px-3 py-1.5 text-xs",
        lg: "h-12 px-5",
        icon: "h-10 w-10 p-0",
      },
    },
    defaultVariants: { variant: "primary", size: "default" },
  },
)

type Props = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonVariants>

export function Button({ className, variant, size, ...props }: Props) {
  return <button className={cn(buttonVariants({ variant, size }), className)} {...props} />
}

