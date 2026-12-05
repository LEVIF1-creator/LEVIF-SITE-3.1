import {setupDirect} from '../lib/direct-runtime.mjs';
const app=setupDirect();
export default {fetch:request=>app.download(request)};
