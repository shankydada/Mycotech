import numpy as np
def layers(net,Z):
    """real weights and real recorded activations of the trained controller"""
    W=[np.array(l['w'] if 'w' in l else l['W']) for l in net['layers']] if isinstance(net['layers'][0],dict) else [np.array(l[0]) for l in net['layers']]
    acts=[np.array([z[k] for z in Z],float) for k in('x','h1','h2','y')]
    for a in acts: a/=max(1e-6,np.abs(a).max())
    W=[w if w.shape==(acts[i+1].shape[1],acts[i].shape[1]) else w.T for i,w in enumerate(W)]
    for i,w in enumerate(W): assert w.shape==(acts[i+1].shape[1],acts[i].shape[1]),(w.shape,[a.shape for a in acts])
    return W,acts
