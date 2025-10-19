import Image from 'next/image';
import Link from 'next/link';
import { Category } from '@/lib/api';
import { Card, CardContent } from '@/components/ui/card';

interface CategoryCardProps {
  category: Category;
}

export default function CategoryCard({ category }: CategoryCardProps) {
  return (
    <Card className="group overflow-hidden transition-all duration-300 hover:shadow-lg">
      <div className="relative aspect-square overflow-hidden">
        <Link href={`/categories/${category.slug}`}>
          <Image
            src={category.image_url || '/placeholder-category.jpg'}
            alt={category.name}
            fill
            className="object-cover transition-transform duration-300 group-hover:scale-105"
          />
          <div className="absolute inset-0 bg-black/40 opacity-0 transition-opacity duration-300 group-hover:opacity-100" />
          <div className="absolute inset-0 flex items-center justify-center">
            <h3 className="text-white text-xl font-bold text-center px-4 opacity-0 transition-opacity duration-300 group-hover:opacity-100">
              {category.name}
            </h3>
          </div>
        </Link>
      </div>

      <CardContent className="p-4">
        <Link href={`/categories/${category.slug}`}>
          <h3 className="font-semibold text-gray-900 hover:text-blue-600 transition-colors text-center">
            {category.name}
          </h3>
        </Link>
        {category.description && (
          <p className="text-sm text-gray-600 text-center mt-2 line-clamp-2">
            {category.description}
          </p>
        )}
      </CardContent>
    </Card>
  );
}