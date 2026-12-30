import * as React from 'react';
import { Slot } from '@radix-ui/react-slot';
import { cva, type VariantProps } from 'class-variance-authority';
import { cn } from '@/lib/utils';

const buttonVariants = cva(
  'inline-flex items-center justify-center gap-2 whitespace-nowrap rounded-xl text-sm font-medium transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#B85D36]/40 focus-visible:ring-offset-2 disabled:pointer-events-none disabled:opacity-50 active:scale-[0.97] cursor-pointer [&_svg]:pointer-events-none [&_svg]:size-4 [&_svg]:shrink-0',
  {
    variants: {
      variant: {
        default:
          'bg-[#B85D36] text-white shadow-xs hover:bg-[#9E4B28] dark:bg-[#E08A63] dark:text-[#1F1A17] dark:hover:bg-[#EA9B76]',
        destructive:
          'bg-red-600 text-white hover:bg-red-700 dark:bg-red-900 dark:text-red-100 dark:hover:bg-red-800',
        outline:
          'border border-[#E6DFD5] dark:border-[#2A2622] bg-white/80 dark:bg-[#181614] hover:bg-[#FBF0EB] hover:border-[#B85D36]/30 hover:text-[#B85D36] dark:hover:bg-[#211E1B] dark:hover:text-[#E08A63]',
        secondary:
          'bg-[#EFECE5] text-[#1F1A17] hover:bg-[#E6DFD5] dark:bg-[#211E1B] dark:text-[#FAF7F2] dark:hover:bg-[#2A2622]',
        ghost:
          'hover:bg-[#FBF0EB] hover:text-[#B85D36] dark:hover:bg-[#211E1B] dark:hover:text-[#E08A63]',
        link: 'text-[#B85D36] dark:text-[#E08A63] border border-transparent hover:border-[#B85D36]/35 hover:bg-[#FBF0EB]/80 dark:hover:border-[#E08A63]/35 dark:hover:bg-[#E08A63]/10',
      },
      size: {
        default: 'h-9 px-4 py-2',
        sm: 'h-8 rounded-xl px-3 text-xs',
        lg: 'h-10 rounded-xl px-6',
        icon: 'h-9 w-9',
      },
    },
    defaultVariants: {
      variant: 'default',
      size: 'default',
    },
  }
);

export interface ButtonProps
  extends React.ButtonHTMLAttributes<HTMLButtonElement>,
    VariantProps<typeof buttonVariants> {
  asChild?: boolean;
}

const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  ({ className, variant, size, asChild = false, ...props }, ref) => {
    const Comp = asChild ? Slot : 'button';
    return (
      <Comp
        className={cn(buttonVariants({ variant, size, className }))}
        ref={ref}
        {...props}
      />
    );
  }
);
Button.displayName = 'Button';

export { Button, buttonVariants };
