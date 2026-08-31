import { PRODUCTS_PATH, USE_MOCK_API } from '../constants/config';
import { mockFetchProducts } from '../mocks/products';
import type { FetchProductsParams, ProductListResponse } from '../types/product';
import { api } from './api';

export async function fetchProducts(
  params: FetchProductsParams,
): Promise<ProductListResponse> {
  if (USE_MOCK_API) {
    return mockFetchProducts(params);
  }
  const { data } = await api.post<ProductListResponse>(PRODUCTS_PATH, params);
  return data;
}
