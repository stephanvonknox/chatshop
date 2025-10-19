'use client';

import { useState, useEffect } from 'react';
import { useParams } from 'next/navigation';
import Link from 'next/link';
import { getOrder } from '@/lib/api';
import { Order } from '@/lib/api';
import { Button } from '@/components/ui/button';
import { Card, CardContent, CardHeader, CardTitle } from '@/components/ui/card';
import { Separator } from '@/components/ui/separator';
import { CheckCircle, Package, Truck, MapPin } from 'lucide-react';

export default function OrderConfirmationPage() {
  const params = useParams();
  const orderId = params.id as string;

  const [order, setOrder] = useState<Order | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const fetchOrder = async () => {
      try {
        const orderData = await getOrder(orderId);
        setOrder(orderData);
      } catch (error) {
        console.error('Error fetching order:', error);
      } finally {
        setLoading(false);
      }
    };

    if (orderId) {
      fetchOrder();
    }
  }, [orderId]);

  if (loading) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="animate-pulse">
          <div className="h-16 bg-gray-200 rounded w-1/2 mx-auto mb-8"></div>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
            <div className="h-96 bg-gray-200 rounded"></div>
            <div className="h-96 bg-gray-200 rounded"></div>
          </div>
        </div>
      </div>
    );
  }

  if (!order) {
    return (
      <div className="container mx-auto px-4 py-8">
        <div className="text-center">
          <h1 className="text-2xl font-bold text-gray-900 mb-4">Order not found</h1>
          <Link href="/" className="text-blue-600 hover:text-blue-800">
            Return to homepage
          </Link>
        </div>
      </div>
    );
  }

  return (
    <div className="container mx-auto px-4 py-8">
      {/* Success Header */}
      <div className="text-center mb-8">
        <div className="inline-flex items-center justify-center w-16 h-16 bg-green-100 rounded-full mb-4">
          <CheckCircle className="w-8 h-8 text-green-600" />
        </div>
        <h1 className="text-3xl font-bold text-gray-900 mb-2">Order Confirmed!</h1>
        <p className="text-gray-600">Thank you for your purchase. Your order has been successfully placed.</p>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-8">
        {/* Order Details */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center">
              <Package className="w-5 h-5 mr-2" />
              Order Details
            </CardTitle>
          </CardHeader>
          <CardContent className="space-y-4">
            <div className="grid grid-cols-2 gap-4">
              <div>
                <p className="text-sm text-gray-600">Order Number</p>
                <p className="font-semibold">#{order.id.slice(-8).toUpperCase()}</p>
              </div>
              <div>
                <p className="text-sm text-gray-600">Order Date</p>
                <p className="font-semibold">
                  {new Date(order.created_at).toLocaleDateString('en-US', {
                    year: 'numeric',
                    month: 'long',
                    day: 'numeric'
                  })}
                </p>
              </div>
            </div>

            <div>
              <p className="text-sm text-gray-600">Status</p>
              <span className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-medium ${
                order.status === 'pending'
                  ? 'bg-yellow-100 text-yellow-800'
                  : order.status === 'processing'
                  ? 'bg-blue-100 text-blue-800'
                  : order.status === 'shipped'
                  ? 'bg-purple-100 text-purple-800'
                  : order.status === 'delivered'
                  ? 'bg-green-100 text-green-800'
                  : 'bg-gray-100 text-gray-800'
              }`}>
                {order.status.charAt(0).toUpperCase() + order.status.slice(1)}
              </span>
            </div>

            <div>
              <p className="text-sm text-gray-600">Total Amount</p>
              <p className="text-2xl font-bold text-gray-900">${order.total_amount.toFixed(2)}</p>
            </div>
          </CardContent>
        </Card>

        {/* Shipping Information */}
        <Card>
          <CardHeader>
            <CardTitle className="flex items-center">
              <Truck className="w-5 h-5 mr-2" />
              Shipping Information
            </CardTitle>
          </CardHeader>
          <CardContent>
            {order.shipping_address && (
              <div className="space-y-2">
                <div className="flex items-start space-x-2">
                  <MapPin className="w-4 h-4 text-gray-400 mt-0.5" />
                  <div>
                    <p className="font-medium">
                      {order.shipping_address.first_name} {order.shipping_address.last_name}
                    </p>
                    <p className="text-sm text-gray-600">
                      {order.shipping_address.address_line_1}
                      {order.shipping_address.address_line_2 && `, ${order.shipping_address.address_line_2}`}
                    </p>
                    <p className="text-sm text-gray-600">
                      {order.shipping_address.city}, {order.shipping_address.state} {order.shipping_address.postal_code}
                    </p>
                    <p className="text-sm text-gray-600">{order.shipping_address.country}</p>
                    {order.shipping_address.email && (
                      <p className="text-sm text-gray-600">{order.shipping_address.email}</p>
                    )}
                    {order.shipping_address.phone && (
                      <p className="text-sm text-gray-600">{order.shipping_address.phone}</p>
                    )}
                  </div>
                </div>
              </div>
            )}
          </CardContent>
        </Card>
      </div>

      {/* Order Timeline */}
      <Card className="mt-8">
        <CardHeader>
          <CardTitle>Order Timeline</CardTitle>
        </CardHeader>
        <CardContent>
          <div className="space-y-4">
            <div className="flex items-center space-x-4">
              <div className="flex-shrink-0 w-8 h-8 bg-green-100 rounded-full flex items-center justify-center">
                <CheckCircle className="w-4 h-4 text-green-600" />
              </div>
              <div>
                <p className="font-medium">Order Placed</p>
                <p className="text-sm text-gray-600">
                  {new Date(order.created_at).toLocaleString()}
                </p>
              </div>
            </div>

            <div className="flex items-center space-x-4">
              <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
                ['processing', 'shipped', 'delivered'].includes(order.status)
                  ? 'bg-green-100'
                  : 'bg-gray-100'
              }`}>
                <Package className={`w-4 h-4 ${
                  ['processing', 'shipped', 'delivered'].includes(order.status)
                    ? 'text-green-600'
                    : 'text-gray-400'
                }`} />
              </div>
              <div>
                <p className="font-medium">Processing Order</p>
                <p className="text-sm text-gray-600">
                  {['processing', 'shipped', 'delivered'].includes(order.status)
                    ? 'Your order is being prepared'
                    : 'Pending'
                  }
                </p>
              </div>
            </div>

            <div className="flex items-center space-x-4">
              <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
                ['shipped', 'delivered'].includes(order.status)
                  ? 'bg-green-100'
                  : 'bg-gray-100'
              }`}>
                <Truck className={`w-4 h-4 ${
                  ['shipped', 'delivered'].includes(order.status)
                    ? 'text-green-600'
                    : 'text-gray-400'
                }`} />
              </div>
              <div>
                <p className="font-medium">Shipped</p>
                <p className="text-sm text-gray-600">
                  {['shipped', 'delivered'].includes(order.status)
                    ? 'Your order has been shipped'
                    : 'Pending'
                  }
                </p>
              </div>
            </div>

            <div className="flex items-center space-x-4">
              <div className={`flex-shrink-0 w-8 h-8 rounded-full flex items-center justify-center ${
                order.status === 'delivered'
                  ? 'bg-green-100'
                  : 'bg-gray-100'
              }`}>
                <CheckCircle className={`w-4 h-4 ${
                  order.status === 'delivered'
                    ? 'text-green-600'
                    : 'text-gray-400'
                }`} />
              </div>
              <div>
                <p className="font-medium">Delivered</p>
                <p className="text-sm text-gray-600">
                  {order.status === 'delivered'
                    ? 'Your order has been delivered'
                    : 'Pending'
                  }
                </p>
              </div>
            </div>
          </div>
        </CardContent>
      </Card>

      {/* Actions */}
      <div className="mt-8 text-center space-x-4">
        <Link href="/">
          <Button>Continue Shopping</Button>
        </Link>
        <Link href="/orders">
          <Button variant="outline">View All Orders</Button>
        </Link>
      </div>

      {/* Support Information */}
      <div className="mt-12 bg-gray-50 rounded-lg p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Need Help?</h3>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="text-center">
            <p className="font-medium text-gray-900">Track Your Order</p>
            <p className="text-sm text-gray-600">Check the status anytime</p>
          </div>
          <div className="text-center">
            <p className="font-medium text-gray-900">Customer Support</p>
            <p className="text-sm text-gray-600">support@honey.com</p>
          </div>
          <div className="text-center">
            <p className="font-medium text-gray-900">Returns & Exchanges</p>
            <p className="text-sm text-gray-600">30-day return policy</p>
          </div>
        </div>
      </div>
    </div>
  );
}