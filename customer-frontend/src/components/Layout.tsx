'use client';

import { useState, useEffect } from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { getCategories } from '@/lib/api';
import { Category } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Badge } from '@/components/ui/badge';
import {
  Search,
  ShoppingCart,
  User,
  Menu,
  X,
  Heart,
  Phone,
  Mail,
  MapPin
} from 'lucide-react';
import { Sheet, SheetContent, SheetTrigger } from '@/components/ui/sheet';

interface LayoutProps {
  children: React.ReactNode;
}

export default function Layout({ children }: LayoutProps) {
  const pathname = usePathname();
  const [categories, setCategories] = useState<Category[]>([]);
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  useEffect(() => {
    const fetchCategories = async () => {
      try {
        const categoriesData = await getCategories({ active_only: true });
        setCategories(categoriesData);
      } catch (error) {
        console.error('Error fetching categories:', error);
      }
    };

    fetchCategories();
  }, []);

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      // In a real app, this would navigate to search results
      console.log('Searching for:', searchQuery);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50">
      {/* Header */}
      <header className="bg-white shadow-sm border-b">
        {/* Top Bar */}
        <div className="bg-gray-900 text-white text-sm">
          <div className="container mx-auto px-4 py-2">
            <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between space-y-2 sm:space-y-0">
              <div className="flex items-center space-x-4">
                <div className="flex items-center space-x-1">
                  <Phone className="w-3 h-3" />
                  <span>(555) 123-4567</span>
                </div>
                <div className="flex items-center space-x-1">
                  <Mail className="w-3 h-3" />
                  <span>support@honey.com</span>
                </div>
              </div>
              <div className="flex items-center space-x-1">
                <MapPin className="w-3 h-3" />
                <span>Free shipping on orders over $50</span>
              </div>
            </div>
          </div>
        </div>

        {/* Main Header */}
        <div className="container mx-auto px-4 py-4">
          <div className="flex items-center justify-between">
            {/* Logo */}
            <Link href="/" className="text-2xl font-bold text-gray-900">
              HONEY
            </Link>

            {/* Desktop Navigation */}
            <nav className="hidden md:flex items-center space-x-8">
              <Link
                href="/"
                className={`text-sm font-medium transition-colors ${
                  pathname === '/' ? 'text-blue-600' : 'text-gray-700 hover:text-blue-600'
                }`}
              >
                Home
              </Link>

              {/* Categories Dropdown */}
              <div className="relative group">
                <button className="text-sm font-medium text-gray-700 hover:text-blue-600 transition-colors">
                  Categories
                </button>
                <div className="absolute top-full left-0 mt-2 w-48 bg-white border border-gray-200 rounded-md shadow-lg opacity-0 invisible group-hover:opacity-100 group-hover:visible transition-all duration-200 z-50">
                  <div className="py-2">
                    {categories.slice(0, 6).map((category) => (
                      <Link
                        key={category.id}
                        href={`/categories/${category.slug}`}
                        className="block px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 hover:text-blue-600"
                      >
                        {category.name}
                      </Link>
                    ))}
                    {categories.length > 6 && (
                      <Link
                        href="/categories"
                        className="block px-4 py-2 text-sm text-blue-600 hover:bg-gray-50 font-medium"
                      >
                        View All Categories
                      </Link>
                    )}
                  </div>
                </div>
              </div>

              <Link
                href="/about"
                className={`text-sm font-medium transition-colors ${
                  pathname === '/about' ? 'text-blue-600' : 'text-gray-700 hover:text-blue-600'
                }`}
              >
                About
              </Link>

              <Link
                href="/contact"
                className={`text-sm font-medium transition-colors ${
                  pathname === '/contact' ? 'text-blue-600' : 'text-gray-700 hover:text-blue-600'
                }`}
              >
                Contact
              </Link>
            </nav>

            {/* Search Bar */}
            <div className="hidden lg:flex flex-1 max-w-md mx-8">
              <form onSubmit={handleSearch} className="w-full">
                <div className="relative">
                  <Input
                    type="text"
                    placeholder="Search products..."
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    className="pr-10"
                  />
                  <Button
                    type="submit"
                    variant="ghost"
                    size="sm"
                    className="absolute right-0 top-0 h-full px-3"
                  >
                    <Search className="w-4 h-4" />
                  </Button>
                </div>
              </form>
            </div>

            {/* User Actions */}
            <div className="flex items-center space-x-4">
              <Link href="/wishlist">
                <Button variant="ghost" size="sm">
                  <Heart className="w-5 h-5" />
                </Button>
              </Link>

              <Link href="/cart">
                <Button variant="ghost" size="sm" className="relative">
                  <ShoppingCart className="w-5 h-5" />
                  <Badge className="absolute -top-2 -right-2 h-5 w-5 flex items-center justify-center p-0 text-xs">
                    0
                  </Badge>
                </Button>
              </Link>

              <Link href="/account">
                <Button variant="ghost" size="sm">
                  <User className="w-5 h-5" />
                </Button>
              </Link>

              {/* Mobile Menu Trigger */}
              <Sheet open={mobileMenuOpen} onOpenChange={setMobileMenuOpen}>
                <SheetTrigger asChild>
                  <Button variant="ghost" size="sm" className="md:hidden">
                    <Menu className="w-5 h-5" />
                  </Button>
                </SheetTrigger>
                <SheetContent side="right" className="w-80">
                  <div className="flex flex-col space-y-4 mt-6">
                    <Link
                      href="/"
                      className="text-lg font-medium text-gray-900"
                      onClick={() => setMobileMenuOpen(false)}
                    >
                      Home
                    </Link>

                    <div>
                      <h3 className="text-lg font-medium text-gray-900 mb-2">Categories</h3>
                      <div className="space-y-2">
                        {categories.map((category) => (
                          <Link
                            key={category.id}
                            href={`/categories/${category.slug}`}
                            className="block text-gray-700 hover:text-blue-600"
                            onClick={() => setMobileMenuOpen(false)}
                          >
                            {category.name}
                          </Link>
                        ))}
                      </div>
                    </div>

                    <Link
                      href="/about"
                      className="text-lg font-medium text-gray-900"
                      onClick={() => setMobileMenuOpen(false)}
                    >
                      About
                    </Link>

                    <Link
                      href="/contact"
                      className="text-lg font-medium text-gray-900"
                      onClick={() => setMobileMenuOpen(false)}
                    >
                      Contact
                    </Link>

                    {/* Mobile Search */}
                    <div className="pt-4 border-t">
                      <form onSubmit={handleSearch}>
                        <div className="relative">
                          <Input
                            type="text"
                            placeholder="Search products..."
                            value={searchQuery}
                            onChange={(e) => setSearchQuery(e.target.value)}
                            className="pr-10"
                          />
                          <Button
                            type="submit"
                            variant="ghost"
                            size="sm"
                            className="absolute right-0 top-0 h-full px-3"
                          >
                            <Search className="w-4 h-4" />
                          </Button>
                        </div>
                      </form>
                    </div>
                  </div>
                </SheetContent>
              </Sheet>
            </div>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1">
        {children}
      </main>

      {/* Footer */}
      <footer className="bg-gray-900 text-white mt-16">
        <div className="container mx-auto px-4 py-12">
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-8">
            {/* Company Info */}
            <div>
              <h3 className="text-lg font-semibold mb-4">HONEY</h3>
              <p className="text-gray-400 mb-4">
                Your trusted source for quality products. We offer fast shipping,
                secure payments, and excellent customer service.
              </p>
              <div className="flex space-x-4">
                <a href="#" className="text-gray-400 hover:text-white transition-colors">
                  <span className="sr-only">Facebook</span>
                  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M24 12.073c0-6.627-5.373-12-12-12s-12 5.373-12 12c0 5.99 4.388 10.954 10.125 11.854v-8.385H7.078v-3.47h3.047V9.43c0-3.007 1.792-4.669 4.533-4.669 1.312 0 2.686.235 2.686.235v2.953H15.83c-1.491 0-1.956.925-1.956 1.874v2.25h3.328l-.532 3.47h-2.796v8.385C19.612 23.027 24 18.062 24 12.073z"/>
                  </svg>
                </a>
                <a href="#" className="text-gray-400 hover:text-white transition-colors">
                  <span className="sr-only">Twitter</span>
                  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M23.953 4.57a10 10 0 01-2.825.775 4.958 4.958 0 002.163-2.723c-.951.555-2.005.959-3.127 1.184a4.92 4.92 0 00-8.384 4.482C7.69 8.095 4.067 6.13 1.64 3.162a4.822 4.822 0 00-.666 2.475c0 1.71.87 3.213 2.188 4.096a4.904 4.904 0 01-2.228-.616v.06a4.923 4.923 0 003.946 4.827 4.996 4.996 0 01-2.212.085 4.936 4.936 0 004.604 3.417 9.867 9.867 0 01-6.102 2.105c-.39 0-.779-.023-1.17-.067a13.995 13.995 0 007.557 2.209c9.053 0 13.998-7.496 13.998-13.985 0-.21 0-.42-.015-.63A9.935 9.935 0 0024 4.59z"/>
                  </svg>
                </a>
                <a href="#" className="text-gray-400 hover:text-white transition-colors">
                  <span className="sr-only">Instagram</span>
                  <svg className="w-5 h-5" fill="currentColor" viewBox="0 0 24 24">
                    <path d="M12.017 0C8.396 0 7.609.035 6.298.129c-1.31.094-2.207.247-2.996.52a5.845 5.845 0 00-2.122.823A5.845 5.845 0 00.823 3.474C.55 4.263.397 5.16.303 6.47.209 7.781.174 8.568.174 12.189s.035 4.408.129 5.719c.094 1.31.247 2.207.52 2.996.276.788.652 1.46 1.122 2.03a5.845 5.845 0 002.122.823c.789.273 1.686.426 2.996.52 1.311.094 2.098.129 5.719.129s4.408-.035 5.719-.129c1.31-.094 2.207-.247 2.996-.52a5.845 5.845 0 002.122-.823 5.845 5.845 0 001.122-2.03c.273-.789.426-1.686.52-2.996.094-1.311.129-2.098.129-5.719s-.035-4.408-.129-5.719c-.094-1.31-.247-2.207-.52-2.996a5.845 5.845 0 00-1.122-2.03 5.845 5.845 0 00-2.122-.823c-.789-.273-1.686-.426-2.996-.52C16.426.035 15.639 0 12.017 0zm0 1.622c3.508 0 3.927.013 5.313.077 1.28.061 1.973.272 2.426.452a4.22 4.22 0 011.548.753 4.22 4.22 0 01.753 1.548c.18.453.391 1.146.452 2.426.064 1.386.077 1.805.077 5.313s-.013 3.927-.077 5.313c-.061 1.28-.272 1.973-.452 2.426a4.22 4.22 0 01-.753 1.548 4.22 4.22 0 01-1.548.753c-.453.18-1.146.391-2.426.452-1.386.064-1.805.077-5.313.077s-3.927-.013-5.313-.077c-1.28-.061-1.973-.272-2.426-.452a4.22 4.22 0 01-1.548-.753 4.22 4.22 0 01-.753-1.548c-.18-.453-.391-1.146-.452-2.426C1.7 15.944 1.687 15.525 1.687 12.017s.013-3.927.077-5.313c.061-1.28.272-1.973.452-2.426a4.22 4.22 0 01.753-1.548 4.22 4.22 0 011.548-.753c.453-.18 1.146-.391 2.426-.452 1.386-.064 1.805-.077 5.313-.077z"/>
                    <path d="M12.017 5.838a6.162 6.162 0 100 12.324 6.162 6.162 0 000-12.324zm0 10.162a4 4 0 110-8 4 4 0 010 8zm6.406-11.845a1.44 1.44 0 11-2.88 0 1.44 1.44 0 012.88 0z"/>
                  </svg>
                </a>
              </div>
            </div>

            {/* Quick Links */}
            <div>
              <h3 className="text-lg font-semibold mb-4">Quick Links</h3>
              <ul className="space-y-2">
                <li>
                  <Link href="/about" className="text-gray-400 hover:text-white transition-colors">
                    About Us
                  </Link>
                </li>
                <li>
                  <Link href="/contact" className="text-gray-400 hover:text-white transition-colors">
                    Contact
                  </Link>
                </li>
                <li>
                  <Link href="/shipping" className="text-gray-400 hover:text-white transition-colors">
                    Shipping Info
                  </Link>
                </li>
                <li>
                  <Link href="/returns" className="text-gray-400 hover:text-white transition-colors">
                    Returns
                  </Link>
                </li>
                <li>
                  <Link href="/faq" className="text-gray-400 hover:text-white transition-colors">
                    FAQ
                  </Link>
                </li>
              </ul>
            </div>

            {/* Categories */}
            <div>
              <h3 className="text-lg font-semibold mb-4">Categories</h3>
              <ul className="space-y-2">
                {categories.slice(0, 5).map((category) => (
                  <li key={category.id}>
                    <Link
                      href={`/categories/${category.slug}`}
                      className="text-gray-400 hover:text-white transition-colors"
                    >
                      {category.name}
                    </Link>
                  </li>
                ))}
              </ul>
            </div>

            {/* Contact Info */}
            <div>
              <h3 className="text-lg font-semibold mb-4">Contact Info</h3>
              <div className="space-y-2 text-gray-400">
                <p>123 Business St.</p>
                <p>Suite 100</p>
                <p>City, State 12345</p>
                <p className="mt-4">
                  <a href="tel:+15551234567" className="hover:text-white transition-colors">
                    (555) 123-4567
                  </a>
                </p>
                <p>
                  <a href="mailto:support@honey.com" className="hover:text-white transition-colors">
                    support@honey.com
                  </a>
                </p>
              </div>
            </div>
          </div>

          <div className="border-t border-gray-800 mt-8 pt-8 text-center text-gray-400">
            <p>&copy; 2024 HONEY. All rights reserved.</p>
          </div>
        </div>
      </footer>
    </div>
  );
}