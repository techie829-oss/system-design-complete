# Sharding under unequal demand

A regional shop has four catalogue shards and plans to add a fifth. Measure how many keys change owners and how much live demand moves with them. Those two quantities can tell very different stories.

## Run the experiment

Open a terminal in this folder with Python 3.10 or newer. Only standard libraries are used. The demo works offline in memory.

```sh
python3 app.py --demo
python3 app.py --test
```

The tests should end with `OK`. With 128 points per machine the demo moves 3,946 of 20,000 catalogue keys. The busiest server receives 1.09 times the mean load. Adding one popular broadcast changes the ratio to 4.20. Look for 83,946 requests changing owners across 100,000 requests.

## Read the model

`Ring(nodes, replicas)` hashes stable machine names and numbered virtual points with SHA-256. Here replicas counts positions on the ring. Each key has one physical owner. `route(key)` searches sorted positions for the first point at or beyond the key hash and wraps to the beginning if necessary. `compare(before, after, traffic)` takes positive one-minute request counts and reports movement plus final load by server.

One point per node moves fewer keys in this particular sample because the new node owns a smaller share. More points smooth placement but consume memory. All traffic for a single key still follows one route.

## Failure boundaries

Empty fleets, duplicate names and invalid demand are rejected. Removing a failed machine reroutes its keys but cannot recover stored bytes. A real migration needs data copies, coordinated membership versions and safe cutover before retiring an owner.

## Extend it

1. Remove delhi-c. Verify every changed key previously belonged to delhi-c.
2. Try 16, 64 and 256 points. Compare peak load and movement without assuming each increase helps.
3. Split the read-only broadcast across eight cache keys of 10,000 requests each. Preserve the total and compare the peak ratio. Consider how all copies would expire together.
