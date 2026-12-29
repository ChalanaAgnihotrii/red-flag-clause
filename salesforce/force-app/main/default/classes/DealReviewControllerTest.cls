@IsTest
private class DealReviewControllerTest {
    /** Stands in for the web API and remembers the last request. */
    private class FakeApi implements HttpCalloutMock {
        Integer code = 200;
        String status = 'waiting';
        HttpRequest last;

        public HttpResponse respond(HttpRequest request) {
            last = request;
            HttpResponse response = new HttpResponse();
            response.setStatusCode(code);
            response.setBody(JSON.serialize(new Map<String, Object>{
                'id' => 'abc123', 'status' => status, 'brand' => 'Dummy Denim Co.', 'draft' => 'Hello', 'draft_id' => 'd1',
                'risks' => new List<Object>{ new Map<String, Object>{
                    'term' => 'ai_use', 'label' => 'AI use', 'rating' => 'red', 'why' => 'No limit.', 'ask' => 'Remove it.',
                    'needs_a_person' => true, 'quote' => 'may train AI models', 'span' => new List<Integer>{ 1, 5 }
                } }
            }));
            return response;
        }
    }

    private static FakeApi fake(String status) {
        FakeApi api = new FakeApi();
        api.status = status;
        Test.setMock(HttpCalloutMock.class, api);
        return api;
    }

    private static Brand_Deal__c deal(String reviewId) {
        Brand_Deal__c deal = new Brand_Deal__c(
            Name = 'Summer reel', Brand__c = 'Dummy Denim Co.', Creator__c = 'Sample Creator',
            Sample_Id__c = '01', Review_Id__c = reviewId,
            Status__c = reviewId == null ? 'New' : 'Waiting'
        );
        insert deal;
        return deal;
    }

    private static Brand_Deal__c read(Brand_Deal__c deal) {
        return [SELECT Status__c, Review_Id__c, Reply__c, (SELECT Rating__c, Needs_A_Person__c FROM Contract_Terms__r)
                FROM Brand_Deal__c WHERE Id = :deal.Id];
    }

    @IsTest
    static void startKeepsTheReviewIdButNoTerms() {
        FakeApi api = fake('working');
        Brand_Deal__c deal = deal(null);
        Test.startTest();
        DealReviewController.start(deal.Id);
        Test.stopTest();
        Assert.areEqual('callout:ClauseAI/reviews', api.last.getEndpoint());
        Brand_Deal__c saved = read(deal);
        Assert.areEqual('abc123', saved.Review_Id__c);
        Assert.areEqual('Working', saved.Status__c);
        Assert.areEqual(0, saved.Contract_Terms__r.size());
    }

    @IsTest
    static void onlyAnApprovalSavesTheTermsAndTheReply() {
        FakeApi api = fake('waiting');
        Brand_Deal__c deal = deal('abc123');
        Test.startTest();
        DealReviewController.refresh(deal.Id);
        Assert.areEqual(0, read(deal).Contract_Terms__r.size());
        api.status = 'saved';
        DealReviewController.decide(deal.Id, 'approve', 'd1', null);
        Test.stopTest();
        Assert.isTrue(api.last.getBody().contains('"draft_id":"d1"'));
        Brand_Deal__c saved = read(deal);
        Assert.areEqual('Hello', saved.Reply__c);
        Assert.areEqual(1, saved.Contract_Terms__r.size());
        Assert.areEqual('Red', saved.Contract_Terms__r[0].Rating__c);
        Assert.isTrue(saved.Contract_Terms__r[0].Needs_A_Person__c);
    }

    @IsTest
    static void anOldDraftCannotBeApproved() {
        FakeApi api = fake('waiting');
        api.code = 409;
        Brand_Deal__c deal = deal('abc123');
        Test.startTest();
        try {
            DealReviewController.decide(deal.Id, 'approve', 'old', null);
            Assert.fail('An old draft was approved.');
        } catch (AuraHandledException error) {
            Assert.isTrue(error.getMessage().contains('latest draft'));
        }
        Test.stopTest();
        Assert.isNull(read(deal).Reply__c);
    }

    @IsTest
    static void aDealWithoutABrandIsNotSent() {
        FakeApi api = fake('working');
        Brand_Deal__c deal = new Brand_Deal__c(Name = 'Empty');
        insert deal;
        try {
            DealReviewController.start(deal.Id);
            Assert.fail('An empty deal was sent.');
        } catch (AuraHandledException error) {
            Assert.isTrue(error.getMessage().contains('Fill in the brand'));
        }
        Assert.isNull(api.last);
    }
}
