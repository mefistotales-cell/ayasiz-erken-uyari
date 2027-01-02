import { handle } from '../server/handler.ts';

export function GET(req: Request): Promise<Response> {
  return handle(req);
}
