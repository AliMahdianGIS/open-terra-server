import type Layer from "./Layer";

/** A layer the server has just converted, as returned by POST /api/layers/. */
export default interface PublishedLayer extends Layer {
  warnings: string[];
}
