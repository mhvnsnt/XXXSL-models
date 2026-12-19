import {NodeIO} from '@gltf-transform/core';
import {ALL_EXTENSIONS} from '@gltf-transform/extensions';
import {prune} from '@gltf-transform/functions';
const io=new NodeIO().registerExtensions(ALL_EXTENSIONS);
const doc=await io.read(process.argv[2]);
let dropped=0;
for(const node of doc.getRoot().listNodes()){
  const ex=node.getExtras()||{}; const w=ex.xxxsl_wardrobe;
  const vis=node.getExtension('KHR_node_visibility')?.getVisible();
  if((w&&w.default_on===false)||vis===false){node.dispose();dropped++;}
}
console.log('dropped alternate nodes',dropped);
await doc.transform(prune());
await io.write(process.argv[3],doc);
