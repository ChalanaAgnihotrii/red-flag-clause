@IsTest
private class WhoCanUseMyContentTest {
    @IsTest
    static void listsOnlyRightsThatCoverTheDays() {
        Brand_Deal__c deal = new Brand_Deal__c(Name = 'Summer reel', Brand__c = 'Dummy Denim Co.');
        insert deal;
        insert new List<Usage_Right__c>{
            right(deal, 'Ended', Date.newInstance(2027, 2, 28)),
            right(deal, 'Instagram', Date.newInstance(2027, 3, 15)),
            right(deal, 'Website', null)
        };
        WhoCanUseMyContent.Request march = new WhoCanUseMyContent.Request();
        march.fromDay = Date.newInstance(2027, 3, 1);
        march.untilDay = Date.newInstance(2027, 3, 31);
        WhoCanUseMyContent.Request lastYear = new WhoCanUseMyContent.Request();
        lastYear.fromDay = Date.newInstance(2026, 1, 1);

        List<WhoCanUseMyContent.Answer> answers =
            WhoCanUseMyContent.find(new List<WhoCanUseMyContent.Request>{ march, lastYear });

        Assert.areEqual(
            'Dummy Denim Co.: Instagram, until 2027-03-15\nDummy Denim Co.: Website, no end date recorded',
            answers[0].text
        );
        Assert.areEqual('No recorded usage rights cover these days.', answers[1].text);
    }

    private static Usage_Right__c right(Brand_Deal__c deal, String channels, Date endsOn) {
        return new Usage_Right__c(
            Name = channels, Brand_Deal__c = deal.Id, Channels__c = channels,
            Starts_On__c = Date.newInstance(2027, 1, 1), Ends_On__c = endsOn
        );
    }
}
