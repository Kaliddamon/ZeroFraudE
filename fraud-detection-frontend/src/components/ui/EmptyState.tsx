import React from 'react';
import { Inbox } from 'lucide-react';
import { cn } from '@/utils';

interface EmptyStateProps {
  title: string;
  description?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}

export function EmptyState({ title, description, icon, action, className }: EmptyStateProps) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center text-center py-10 px-4 text-[#8A929B] font-mono space-y-2',
        className
      )}
    >
      <div className="p-3 rounded-full bg-[#1F2328] border border-[#2D333B] text-[#606770]">
        {icon ?? <Inbox className="w-6 h-6" aria-hidden="true" />}
      </div>
      <p className="text-sm font-semibold text-[#D1D5DB]">{title}</p>
      {description && <p className="text-xs max-w-md">{description}</p>}
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
}