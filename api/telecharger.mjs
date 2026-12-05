import {setup} from '../integration-livraison/lib/runtime.mjs';
const app=setup();
export default {fetch:request=>app.download(request)};
