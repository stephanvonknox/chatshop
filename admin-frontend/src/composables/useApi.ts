import axios from 'axios';
import { ref, computed } from 'vue';
import { useToast } from 'vue-toastification';

const api = axios.create({
  baseURL: import.meta.env.VITE_API_URL || 'http://localhost:3000',
  timeout: 10000
});

// Request interceptor for auth
api.interceptors.request.use((config) => {
  const token = localStorage.getItem('authToken');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Response interceptor for error handling
api.interceptors.response.use(
  (response) => response,
  (error) => {
    const toast = useToast();
    if (error.response?.status === 401) {
      localStorage.removeItem('authToken');
      window.location.href = '/login';
    } else if (error.response?.status >= 500) {
      toast.error('Server error. Please try again later.');
    } else if (error.response?.data?.error) {
      toast.error(error.response.data.error);
    }
    return Promise.reject(error);
  }
);

export function useProducts() {
  const products = ref([]);
  const loading = ref(false);
  const error = ref(null);
  const pagination = ref({
    page: 1,
    limit: 20,
    total: 0,
    totalPages: 0
  });

  const fetchProducts = async (params = {}) => {
    loading.value = true;
    try {
      const response = await api.get('/api/honey/products', { params: { ...pagination.value, ...params } });
      products.value = response.data;
      pagination.value = {
        ...pagination.value,
        total: response.headers['x-total-count'] || 0,
        totalPages: Math.ceil((response.headers['x-total-count'] || 0) / pagination.value.limit)
      };
    } catch (err: any) {
      error.value = err.message;
    } finally {
      loading.value = false;
    }
  };

  const createProduct = async (productData: any) => {
    try {
      const response = await api.post('/api/honey/products', productData);
      products.value.unshift(response.data);
      return response.data;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to create product');
    }
  };

  const updateProduct = async (id: string, productData: any) => {
    try {
      const response = await api.put(`/api/honey/products/${id}`, productData);
      const index = products.value.findIndex((p: any) => p.id === id);
      if (index > -1) {
        products.value[index] = response.data;
      }
      return response.data;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to update product');
    }
  };

  const deleteProduct = async (id: string) => {
    try {
      await api.delete(`/api/honey/products/${id}`);
      products.value = products.value.filter((p: any) => p.id !== id);
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to delete product');
    }
  };

  return {
    products: computed(() => products.value),
    loading: computed(() => loading.value),
    error: computed(() => error.value),
    pagination: computed(() => pagination.value),
    fetchProducts,
    createProduct,
    updateProduct,
    deleteProduct
  };
}

export function useCategories() {
  const categories = ref([]);
  const loading = ref(false);
  const error = ref(null);

  const fetchCategories = async () => {
    loading.value = true;
    try {
      const response = await api.get('/api/honey/categories');
      categories.value = response.data;
    } catch (err: any) {
      error.value = err.message;
    } finally {
      loading.value = false;
    }
  };

  const createCategory = async (categoryData: any) => {
    try {
      const response = await api.post('/api/honey/categories', categoryData);
      categories.value.push(response.data);
      return response.data;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to create category');
    }
  };

  const updateCategory = async (id: string, categoryData: any) => {
    try {
      const response = await api.put(`/api/honey/categories/${id}`, categoryData);
      const index = categories.value.findIndex((c: any) => c.id === id);
      if (index > -1) {
        categories.value[index] = response.data;
      }
      return response.data;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to update category');
    }
  };

  const deleteCategory = async (id: string) => {
    try {
      await api.delete(`/api/honey/categories/${id}`);
      categories.value = categories.value.filter((c: any) => c.id !== id);
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to delete category');
    }
  };

  return {
    categories: computed(() => categories.value),
    loading: computed(() => loading.value),
    error: computed(() => error.value),
    fetchCategories,
    createCategory,
    updateCategory,
    deleteCategory
  };
}

export function useOrders() {
  const orders = ref([]);
  const loading = ref(false);
  const error = ref(null);
  const pagination = ref({
    page: 1,
    limit: 20,
    total: 0,
    totalPages: 0
  });

  const fetchOrders = async (params = {}) => {
    loading.value = true;
    try {
      const response = await api.get('/api/honey/orders', { params: { ...pagination.value, ...params } });
      orders.value = response.data;
      pagination.value = {
        ...pagination.value,
        total: response.headers['x-total-count'] || 0,
        totalPages: Math.ceil((response.headers['x-total-count'] || 0) / pagination.value.limit)
      };
    } catch (err: any) {
      error.value = err.message;
    } finally {
      loading.value = false;
    }
  };

  const updateOrderStatus = async (id: string, status: string) => {
    try {
      const response = await api.put(`/api/honey/orders/${id}`, { status });
      const index = orders.value.findIndex((o: any) => o.id === id);
      if (index > -1) {
        orders.value[index] = response.data;
      }
      return response.data;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to update order');
    }
  };

  return {
    orders: computed(() => orders.value),
    loading: computed(() => loading.value),
    error: computed(() => error.value),
    pagination: computed(() => pagination.value),
    fetchOrders,
    updateOrderStatus
  };
}

export function useAuth() {
  const user = ref(null);
  const isAuthenticated = computed(() => !!user.value);

  const login = async (email: string, password: string) => {
    try {
      const response = await api.post('/auth/login', { email, password });
      const { token, user: userData } = response.data;
      localStorage.setItem('authToken', token);
      user.value = userData;
      return userData;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Login failed');
    }
  };

  const logout = async () => {
    try {
      await api.post('/auth/logout');
    } finally {
      localStorage.removeItem('authToken');
      user.value = null;
    }
  };

  const getProfile = async () => {
    try {
      const response = await api.get('/auth/profile');
      user.value = response.data.user;
      return response.data.user;
    } catch (err: any) {
      throw new Error(err.response?.data?.error || 'Failed to get profile');
    }
  };

  return {
    user: computed(() => user.value),
    isAuthenticated,
    login,
    logout,
    getProfile
  };
}