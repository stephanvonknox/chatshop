'use client';

import { useState } from 'react';
import { Button } from '@/components/ui/button';
import { Input } from '@/components/ui/input';
import { Card, CardContent } from '@/components/ui/card';
import { Mail, CheckCircle } from 'lucide-react';
import { toast } from 'sonner';
import { subscribeNewsletter } from '@/lib/api';

export default function Newsletter() {
  const [email, setEmail] = useState('');
  const [isSubscribed, setIsSubscribed] = useState(false);
  const [isLoading, setIsLoading] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();

    if (!email || !email.includes('@')) {
      toast.error('Please enter a valid email address');
      return;
    }

    setIsLoading(true);

    try {
      const result = await subscribeNewsletter(email);
      setIsSubscribed(true);
      toast.success(result.message || 'Successfully subscribed to our newsletter!');
      setEmail('');
    } catch (error: any) {
      toast.error(error?.response?.data?.error || 'Failed to subscribe. Please try again.');
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <section className="bg-gray-50 py-16">
      <div className="container mx-auto px-4">
        <Card className="max-w-2xl mx-auto">
          <CardContent className="p-8 text-center">
            <div className="mb-6">
              <div className="inline-flex items-center justify-center w-16 h-16 bg-blue-100 rounded-full mb-4">
                {isSubscribed ? (
                  <CheckCircle className="w-8 h-8 text-green-600" />
                ) : (
                  <Mail className="w-8 h-8 text-blue-600" />
                )}
              </div>
              <h2 className="text-3xl font-bold text-gray-900 mb-2">
                {isSubscribed ? 'Thank You!' : 'Stay Updated'}
              </h2>
              <p className="text-gray-600">
                {isSubscribed
                  ? 'You\'ve successfully subscribed to our newsletter. Stay tuned for the latest updates and exclusive offers!'
                  : 'Subscribe to our newsletter and be the first to know about new products, exclusive deals, and special promotions.'
                }
              </p>
            </div>

            {!isSubscribed && (
              <form onSubmit={handleSubmit} className="flex flex-col sm:flex-row gap-4 max-w-md mx-auto">
                <Input
                  type="email"
                  placeholder="Enter your email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="flex-1"
                  required
                />
                <Button type="submit" disabled={isLoading} className="sm:w-auto">
                  {isLoading ? 'Subscribing...' : 'Subscribe'}
                </Button>
              </form>
            )}

            <p className="text-sm text-gray-500 mt-4">
              We respect your privacy. Unsubscribe at any time.
            </p>
          </CardContent>
        </Card>
      </div>
    </section>
  );
}