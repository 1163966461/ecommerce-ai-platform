import { clsx, type ClassValue } from 'clsx';
import { twMerge } from 'tailwind-merge';

/** 合并 Tailwind 类名，后写的类覆盖先写的同类属性 */
export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}