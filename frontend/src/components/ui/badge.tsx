import * as React from 'react';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const badgeVariants = cva(
  'inline-flex items-center rounded-md border px-2.5 py-0.5 text-xs font-semibold transition-colors focus:outline-none focus:ring-2 focus:ring-ring focus:ring-offset-2',
  {
    variants: {
      variant: {
        default:
          'border-transparent bg-[#B85D36] text-white hover:bg-[#9E4B28] dark:bg-[#E08A63] dark:text-[#1F1A17]',
        secondary:
          'border-transparent bg-zinc-100 text-zinc-900 hover:bg-zinc-200/80 dark:bg-zinc-800 dark:text-zinc-100',
        destructive:
          'border-transparent bg-red-600 text-white hover:bg-red-700',
        outline:
          'text-zinc-800 dark:text-zinc-200 border-[#E6DFD5] dark:border-[#24262D]',
        accent:
          'border-[#B85D36]/30 bg-[#B85D36]/10 text-[#B85D36] dark:border-[#E08A63]/30 dark:bg-[#E08A63]/15 dark:text-[#E08A63]',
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
