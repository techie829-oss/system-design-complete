import java.util.*;

// A single-instrument simulation. Prices are integer ticks and quantities are whole units.
public class Main {
    enum Side { BUY, SELL }
    record Fill(String maker, String taker, long price, long units) {}
    record Result(List<Fill> fills, long resting) {}

    static final class Order {
        final String id;
        final Side side;
        final long limit;
        long remaining;

        Order(String id, Side side, long limit, long units) {
            this.id = id;
            this.side = side;
            this.limit = limit;
            this.remaining = units;
        }
    }

    // LinkedHashMap preserves FIFO within each price and permits direct cancellation.
    static final class Book {
        private final NavigableMap<Long, LinkedHashMap<String, Order>> bids =
            new TreeMap<>(Comparator.reverseOrder());
        private final NavigableMap<Long, LinkedHashMap<String, Order>> asks = new TreeMap<>();
        private final Map<String, Order> live = new HashMap<>();
        private final Set<String> seen = new HashSet<>();

        private NavigableMap<Long, LinkedHashMap<String, Order>> levels(Side side) {
            return side == Side.BUY ? bids : asks;
        }

        private void remove(Order order) {
            var own = levels(order.side);
            var level = own.get(order.limit);
            level.remove(order.id);
            if (level.isEmpty()) own.remove(order.limit);
            live.remove(order.id);
        }

        synchronized Result submit(String id, Side side, long limit, long units) {
            if (id == null || id.isBlank() || side == null || limit <= 0 || units <= 0)
                throw new IllegalArgumentException("Missing ID or side, or nonpositive terms");
            if (!seen.add(id)) throw new IllegalArgumentException("Duplicate order ID");
            Order incoming = new Order(id, side, limit, units);
            var opposite = side == Side.BUY ? asks : bids;
            List<Fill> fills = new ArrayList<>();
            while (incoming.remaining > 0 && !opposite.isEmpty()) {
                var best = opposite.firstEntry();
                long price = best.getKey();
                if (side == Side.BUY ? price > limit : price < limit) break;
                Order maker = best.getValue().values().iterator().next();
                long quantity = Math.min(maker.remaining, incoming.remaining);
                fills.add(new Fill(maker.id, id, price, quantity));
                maker.remaining -= quantity;
                incoming.remaining -= quantity;
                if (maker.remaining == 0) remove(maker);
            }
            if (incoming.remaining > 0) {
                var level = levels(side).computeIfAbsent(limit, p -> new LinkedHashMap<>());
                level.put(id, incoming);
                live.put(id, incoming);
            }
            return new Result(List.copyOf(fills), incoming.remaining);
        }

        synchronized long cancel(String id) {
            Order order = live.get(id);
            if (order == null) return 0;
            remove(order);
            return order.remaining;
        }

        synchronized long remaining(String id) {
            Order order = live.get(id);
            return order == null ? 0 : order.remaining;
        }

        synchronized OptionalLong best(Side side) {
            var book = levels(Objects.requireNonNull(side));
            return book.isEmpty() ? OptionalLong.empty() : OptionalLong.of(book.firstKey());
        }
    }

    static Book seed() {
        Book book = new Book();
        book.submit("S1", Side.SELL, 105, 5);
        book.submit("S2", Side.SELL, 103, 3);
        book.submit("S3", Side.SELL, 103, 4);
        return book;
    }
    static void demo() {
        Book book = seed();
        Result result = book.submit("B1", Side.BUY, 105, 6);
        result.fills().forEach(System.out::println);
        System.out.println("S3 units cancelled = " + book.cancel("S3"));
        System.out.println("S3 repeated cancellation = " + book.cancel("S3"));
        book.submit("B2", Side.BUY, 104, 2);
        System.out.printf("Best bid %d, best ask %d%n", book.best(Side.BUY).orElseThrow(),
                          book.best(Side.SELL).orElseThrow());
    }

    static int checks;
    static void check(boolean ok) {
        if (!ok) throw new AssertionError("Failed check " + (checks + 1));
        checks++;
    }
    static void invalid(Runnable action) {
        try { action.run(); }
        catch (IllegalArgumentException e) { checks++; return; }
        throw new AssertionError("Expected invalid order");
    }
    static void test() {
        Book book = seed();
        invalid(() -> book.submit("B1", Side.BUY, 105, 0));
        invalid(() -> book.submit("", Side.BUY, 100, 1));
        invalid(() -> book.submit("X", Side.SELL, -1, 2));
        Result r = book.submit("B1", Side.BUY, 105, 6);
        check(r.fills().equals(List.of(new Fill("S2","B1",103,3), new Fill("S3","B1",103,3))));
        check(r.resting() == 0 && book.remaining("S3") == 1);
        check(book.cancel("S3") == 1 && book.cancel("S3") == 0);
        check(book.best(Side.SELL).orElseThrow() == 105);
        invalid(() -> book.submit("B1", Side.BUY, 100, 2));
        invalid(() -> book.submit("S3", Side.SELL, 105, 1));
        book.submit("B2", Side.BUY, 104, 2);
        book.submit("B3", Side.BUY, 102, 3);
        check(book.best(Side.BUY).orElseThrow() == 104);
        Result sweep = book.submit("S4", Side.SELL, 101, 7);
        check(sweep.fills().equals(List.of(new Fill("B2","S4",104,2), new Fill("B3","S4",102,3))));
        check(sweep.resting() == 2 && book.best(Side.BUY).isEmpty());
        check(book.cancel("B2") == 0 && book.remaining("S1") == 5);
        Result partial = book.submit("B4", Side.BUY, 101, 4);
        check(partial.resting() == 2 && book.best(Side.SELL).orElseThrow() == 105);
        check(book.cancel("B4") == 2 && book.best(Side.BUY).isEmpty());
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
