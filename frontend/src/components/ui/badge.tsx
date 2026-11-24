import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center rounded-md border px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2',
  {
    variants: {
      variant: {
        default:
          'border-transparent bg-[#1B3B6F] text-white hover:bg-[#142D57] dark:bg-[#6B94E8] dark:text-[#0C0D0E]',
        secondary:
          'border-transparent bg-zinc-100 text-zinc-900 hover:bg-zinc-200/80 dark:bg-zinc-800 dark:text-zinc-100',
        destructive:
          'border-transparent bg-red-600 text-white hover:bg-red-700',
        outline:
          'text-zinc-800 dark:text-zinc-200 border-[#E5E7EB] dark:border-[#24262D]',
        accent:
          'border-[#1B3B6F]/30 bg-[#1B3B6F]/10 text-[#1B3B6F] dark:border-[#6B94E8]/30 dark:bg-[#6B94E8]/15 dark:text-[#6B94E8]',
      },
    },
    defaultVariants: {
      variant: 'default',
    },
  }
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>,
    VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return (
    <div className={cn(badgeVariants({ variant }), className)} {...props} />
  );
}

export { Badge, badgeVariants };
