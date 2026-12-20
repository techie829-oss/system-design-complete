import java.util.*;

// One process owns the lot. Times are whole minutes on a monotonic timeline.
public class Main {
    enum Kind { BIKE, CAR }
    enum State { ACTIVE, CLOSED }
    record Bay(String id, Kind kind) {}
    record Ticket(long id, String plate, Bay bay, long entered) {}
    record Receipt(Ticket ticket, long exited, long paise) {}

    // The contract permits zero fees but never negative ones. Implementations are pure.
    interface PricePolicy { long quote(Kind kind, long minutes); }

    static final class Hourly implements PricePolicy {
        public long quote(Kind kind, long minutes) {
            if (minutes < 0) throw new IllegalArgumentException("Negative stay");
            long hours = minutes == 0 ? 0 : 1 + (minutes - 1) / 60;
            return Math.multiplyExact(hours, kind == Kind.CAR ? 3000L : 1000L);
        }
    }

    record Capped(PricePolicy base, long maxPaise) implements PricePolicy {
        Capped {
            Objects.requireNonNull(base);
            if (maxPaise < 0) throw new IllegalArgumentException("Negative cap");
        }
        public long quote(Kind kind, long minutes) {
            long price = base.quote(kind, minutes);
            if (price < 0) throw new IllegalStateException("Invalid tariff");
            return Math.min(price, maxPaise);
        }
    }

    static final class Lot {
        private final List<Bay> bays;
        private final PricePolicy prices;
        private final Map<String, Ticket> byPlate = new HashMap<>();
        private final Map<Bay, Ticket> occupied = new HashMap<>();
        private final Map<Long, Ticket> active = new HashMap<>();
        private final Map<Long, Receipt> closed = new HashMap<>();
        private long nextId = 1, lastChange;

        Lot(List<Bay> bays, PricePolicy prices) {
            this.bays = List.copyOf(bays);
            this.prices = Objects.requireNonNull(prices);
            Set<String> ids = new HashSet<>();
            for (Bay bay : bays)
                if (bay.id() == null || bay.id().isBlank() || bay.kind() == null || !ids.add(bay.id()))
                    throw new IllegalArgumentException("Bad or duplicate bay");
        }

        synchronized Ticket enter(String raw, Kind kind, long now) {
            String plate = raw == null ? "" : raw.strip().toUpperCase(Locale.ROOT);
            if (!plate.matches("[A-Z0-9-]{3,16}") || kind == null || now < lastChange)
                throw new IllegalArgumentException("Invalid entry");
            if (byPlate.containsKey(plate)) throw new IllegalStateException("Already parked");
            Bay bay = bays.stream()
                .filter(b -> b.kind() == kind && !occupied.containsKey(b))
                .findFirst().orElseThrow(() -> new IllegalStateException("No compatible bay"));
            Ticket t = new Ticket(nextId++, plate, bay, now);
            active.put(t.id(), t);
            occupied.put(bay, t);
            byPlate.put(plate, t);
            lastChange = now;
            return t;
        }

        synchronized Receipt exit(long id, long now) {
            // A retried exit cannot release a bay already assigned to a new driver.
            if (closed.containsKey(id)) return closed.get(id);
            Ticket t = active.get(id);
            if (t == null || now < lastChange) throw new IllegalArgumentException("Invalid exit");
            long fee = prices.quote(t.bay().kind(), now - t.entered());
            if (fee < 0) throw new IllegalStateException("Invalid tariff");
            Receipt r = new Receipt(t, now, fee);
            occupied.remove(t.bay());
            byPlate.remove(t.plate());
            active.remove(id);
            closed.put(id, r);
            lastChange = now;
            return r;
        }

        synchronized State state(long id) {
            if (active.containsKey(id)) return State.ACTIVE;
            if (closed.containsKey(id)) return State.CLOSED;
            throw new IllegalArgumentException("Unknown ticket");
        }
    }

    static Lot sample() {
        return new Lot(List.of(new Bay("B01", Kind.BIKE), new Bay("C01", Kind.CAR)),
                       new Capped(new Hourly(), 7500));
    }

    static void demo() {
        Lot lot = sample();
        Ticket car = lot.enter("KA01AB1042", Kind.CAR, 540);
        Ticket bike = lot.enter("DL04K2110", Kind.BIKE, 545);
        System.out.printf("Car #%d -> %s, bike #%d -> %s%n", car.id(), car.bay().id(),
                          bike.id(), bike.bay().id());
        Receipt paid = lot.exit(car.id(), 601);
        System.out.printf("61 min -> %d paise, state %s%n", paid.paise(), lot.state(car.id()));
        Ticket next = lot.enter("KA02CN5120", Kind.CAR, 602);
        System.out.printf("Replay -> %d paise, ticket #%d remains %s%n",
                          lot.exit(car.id(), 603).paise(), next.id(), lot.state(next.id()));
        System.out.printf("Bike 500 min -> %d paise with cap%n", lot.exit(bike.id(), 1045).paise());
    }

    static int checks;
    static void check(boolean condition) {
        if (!condition) throw new AssertionError("Failed check " + (checks + 1));
        checks++;
    }
    static void rejects(Class<? extends RuntimeException> type, Runnable action) {
        try { action.run(); }
        catch (RuntimeException ex) { check(type.isInstance(ex)); return; }
        throw new AssertionError("Expected " + type.getSimpleName());
    }
    static void test() {
        Lot lot = sample();
        rejects(IllegalArgumentException.class, () -> lot.enter("", Kind.CAR, 1));
        Ticket first = lot.enter("mh01abc", Kind.CAR, 10);
        check(first.plate().equals("MH01ABC") && lot.state(1) == State.ACTIVE);
        rejects(IllegalStateException.class, () -> lot.enter(" MH01abc ", Kind.BIKE, 11));
        rejects(IllegalStateException.class, () -> lot.enter("MH02XYZ", Kind.CAR, 12));
        rejects(IllegalArgumentException.class, () -> lot.exit(1, 9));
        Receipt r = lot.exit(1, 70);
        check(r.paise() == 3000 && lot.state(1) == State.CLOSED);
        Ticket second = lot.enter("MH02XYZ", Kind.CAR, 71);
        check(lot.exit(1, 80).equals(r) && lot.state(second.id()) == State.ACTIVE);
        rejects(IllegalStateException.class, () -> lot.enter("MH03XYZ", Kind.CAR, 81));
        check(lot.exit(2, 132).paise() == 6000);
        check(lot.exit(lot.enter("ZX3", Kind.CAR, 140).id(), 600).paise() == 7500);
        check(new Hourly().quote(Kind.BIKE, 0) == 0);
        rejects(IllegalArgumentException.class, () -> lot.exit(99, 601));
        Lot bad = new Lot(List.of(new Bay("B", Kind.BIKE)), (k,m) -> -1);
        bad.enter("XYZ", Kind.BIKE, 1);
        rejects(IllegalStateException.class, () -> bad.exit(1, 5));
        check(bad.state(1) == State.ACTIVE);
        System.out.println("PASS " + checks + " checks");
    }

    public static void main(String[] args) {
        if (args.length != 1) throw new IllegalArgumentException("Use --demo or --test");
        switch (args[0]) {
            case "--demo" -> demo();
            case "--test" -> test();
            default -> throw new IllegalArgumentException("Use --demo or --test");
        }
    }
}
