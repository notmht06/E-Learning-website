'use client';

import * as React from 'react';
import Link from 'next/link';
import { BookOpen, Bookmark, ExternalLink, FileText } from 'lucide-react';
import { useLanguage } from '@/context/LanguageContext';
import { useBookmarks } from '@/hooks/useBookmarks';
import { Book } from '@/lib/data';
import { getLocalizedBook, getLocalizedSubject } from '@/lib/localization';
import { triggerTactileHaptic } from '@/lib/haptics';
import {
  Card,
  CardHeader,
  CardTitle,
  CardDescription,
  CardContent,
  CardFooter,
  Badge,
  Button,
} from '@/components/ui';

interface MasterpieceBookCardProps {
  book: Book;
  onOpenBookReader?: (bookId: string) => void;
  onAddToCart?: (book: Book) => void;
}

export function MasterpieceBookCard({
  book,
  onOpenBookReader,
  onAddToCart,
}: MasterpieceBookCardProps) {
  const { currentLang, toLocale, dict } = useLanguage();
  const { isBookmarked, toggleBookmark } = useBookmarks();

  const locBook = getLocalizedBook(book, currentLang);
  const title = locBook?.title || book.title_fa;
  const desc = locBook?.desc || book.desc_fa;
  const price = locBook?.price || book.price_fa;
  const bookmarked = isBookmarked(book.id);

  const getFormatBadge = () => {
    switch (book.id) {
      case 'book1':
        return dict.book_format_hardcover;
      case 'book2':
        return dict.book_format_leather;
      case 'book3':
        return dict.book_format_paperback;
      case 'book4':
      default:
        return dict.book_format_vaziri;
    }
  };

  const handleBookmarkClick = (e: React.MouseEvent) => {
    e.preventDefault();
    e.stopPropagation();
    triggerTactileHaptic('ribbon');
    toggleBookmark(book.id);
  };

  return (
    <Card className="flex flex-col justify-between hover:border-[#B85D36]/50 dark:hover:border-[#E08A63]/50 transition-[color,background-color,border-color,opacity,transform,box-shadow] duration-200">
      <CardHeader className="space-y-2 pb-3">
        <div className="flex items-center justify-between gap-2">
          <Badge variant="accent" className="text-[11px]">
            {getLocalizedSubject(book.subjectCategory || 'فلسفه', currentLang)}
          </Badge>
          <Button
            variant="ghost"
            size="icon"
            onClick={handleBookmarkClick}
            aria-label={dict.action_bookmark}
            className="h-8 w-8 rounded-lg border border-transparent text-zinc-500 hover:border-[#B85D36]/40 hover:bg-[#FBF0EB] hover:text-[#B85D36] dark:hover:border-[#E08A63]/40 dark:hover:bg-[#E08A63]/10 dark:hover:text-[#E08A63] transition-[color,background-color,border-color,transform] duration-200"
          >
            <Bookmark className={`h-4 w-4 ${bookmarked ? 'fill-[#B85D36] text-[#B85D36] dark:fill-[#E08A63] dark:text-[#E08A63]' : ''}`} />
          </Button>
        </div>

        <CardTitle className="text-sm font-bold text-zinc-900 dark:text-zinc-100 line-clamp-1">
          {title}
        </CardTitle>
        <CardDescription className="line-clamp-2 text-xs text-zinc-500 dark:text-zinc-400">
          {desc}
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-2 pb-4 text-xs font-mono text-zinc-500 dark:text-zinc-400 border-t border-zinc-100 dark:border-zinc-800/60 pt-3">
        <div className="flex items-center justify-between">
          <span className="text-[11px] bg-zinc-100 dark:bg-zinc-800 px-2 py-0.5 rounded text-zinc-700 dark:text-zinc-300">
            {getFormatBadge()}
          </span>
          <span className="font-bold text-zinc-900 dark:text-zinc-100">{price}</span>
        </div>
        {book.pages_count ? (
          <div className="flex items-center justify-between text-[11px]">
            <span>{dict.catalog_pages_count.replace('{count}', toLocale(book.pages_count))}</span>
          </div>
        ) : null}
      </CardContent>

      <CardFooter className="flex items-center gap-2 pt-0">
        <Button
          variant="outline"
          size="sm"
          className="flex-1 text-xs"
          onClick={() => onOpenBookReader?.(book.id)}
        >
          <FileText className="h-3.5 w-3.5" />
          <span>{dict.catalog_read_sample}</span>
        </Button>
        <Button
          variant="default"
          size="sm"
          className="flex-1 text-xs"
          onClick={() => onAddToCart?.(book)}
        >
          <BookOpen className="h-3.5 w-3.5" />
          <span>{dict.catalog_buy_now}</span>
        </Button>
      </CardFooter>
    </Card>
  );
}
