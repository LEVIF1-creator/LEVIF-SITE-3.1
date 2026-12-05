import {setupDirect} from '../integration-livraison/lib/direct-runtime.mjs';
const app=setupDirect();
export default {fetch:request=>app.download(request)};
